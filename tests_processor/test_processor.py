import struct
from datetime import date
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from docx import Document
from openpyxl import Workbook
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from ingestion.normalize import clean, chunks
from ingestion.readers import read
from ingestion.store import authorized, database, history, ingest, review, search
from ingestion.vectors import demo, similarities


def receipt():
    img = Image.new("RGB", (1180, 300), "white")
    draw = ImageDraw.Draw(img)
    for n, line in enumerate(["INVOICE 123", "TOTAL 1250000 VND"]):
        draw.text((40, 20 + n * 115), line, font=ImageFont.load_default(size=60), fill="black")
    return img


class Processor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.path = self.root / "doc.md"
        self.path.write_text("# Chính sách\nCông nợ quá hạn 30 ngày.", encoding="utf8")
        self.cm = database(self.root / "idx.sqlite3")
        self.db = self.cm.__enter__()
        self.addCleanup(self.cm.__exit__, None, None, None)

    def add(self, roles=("finance",), tenant="sen", name="d1"):
        return ingest(self.db, self.path, tenant, name, roles)

    def test_formats(self):
        self.assertEqual(clean("1/2/2026 1.250.000 đ -1,234.56 USD 13,5 EUR")[0],
                         "2026-02-01 1250000 VND -1234.56 USD 13.50 EUR")
        for item in ("31/02/2026", "2026-02-31", "1.23 VND", "1.2.3 USD"):
            with self.assertRaises(ValueError):
                clean(item)

    def test_redaction_before_storage(self):
        self.path.write_text("# a@example.org\n0901 234 567 | CCCD: 012345678901 | Họ tên: Nguyễn B\n"
                             "STK: 12345678 | Địa chỉ: Quận 7", encoding="utf8")
        self.add()
        sql = "".join(self.db.iterdump())
        for item in ("a@example", "0901", "012345", "Nguyễn", "12345678", "Quận"):
            self.assertNotIn(item, sql)
        self.assertIn("[PHONE]", sql)

    def test_sections(self):
        content = "# Quy định\n" + ("hạn mức " * 210) + "\nĐiều 2. Hoàn trả\nCó biên lai."
        data = chunks(read(content.encode(), ".md"))
        self.assertEqual(data[0]["section"], "Quy định")
        self.assertTrue(all(len(c["text"]) <= 900 for c in data))
        self.assertEqual(data[-1]["section"], "Điều 2. Hoàn trả")

    def test_csv_citation_and_search(self):
        self.path = Path(__file__).resolve().parents[1] / "examples/processor/cong-no.csv"
        self.assertEqual(self.add()["chunks"], 2)
        answer = search(self.db, "sen", "finance", "Công nợ quá hạn")
        for part in ("CSV R2", "1250000 VND", "[EMAIL]", "2026-12-22"):
            self.assertIn(part, answer)
        self.assertNotIn("HD-102", answer)
        self.assertNotIn("1250000", search(self.db, "sen", "sales", "Công nợ quá hạn"))

    def test_content_version_and_acl(self):
        self.add()
        self.assertEqual(self.add()["status"], "unchanged")
        with self.assertRaises(ValueError):
            self.add(name="other")
        self.assertEqual(self.add(tenant="other")["version"], 1)
        self.assertFalse(authorized(self.db, "unknown", "finance"))
        self.assertEqual(self.add(["sales"])["version"], 2)
        self.assertFalse(authorized(self.db, "sen", "finance"))
        self.path.write_text("Công nợ quá hạn 45 ngày.", encoding="utf8")
        self.assertEqual(self.add(["sales"])["version"], 3)
        self.assertEqual(len(history(self.db, "sen", "d1")), 3)
        answer = search(self.db, "sen", "sales", "Công nợ quá hạn")
        self.assertIn("45 ngày", answer)
        self.assertNotIn("30 ngày", answer)
        with self.assertRaises(ValueError):
            self.add([])

    def test_conflict_not_hidden(self):
        self.add()
        self.path.write_text("Công nợ quá hạn 60 ngày.", encoding="utf8")
        self.add(name="d2")
        for flag in (True, False):
            self.assertIn("đối chiếu", search(self.db, "sen", "finance", "công nợ quá hạn", flag))

    def test_excel(self):
        wb = Workbook()
        s = wb.active
        s.title = "Sales"
        s.append(["Date", "Total USD"])
        s.append([date(2026, 12, 22), 1234.5])
        self.path = self.root / "in.xlsx"
        wb.save(self.path)
        self.add()
        payload = str(authorized(self.db, "sen", "finance"))
        self.assertIn("1234.50 USD", payload)
        self.assertIn("2026-12-22", payload)
        s["B2"] = "=1+1"
        wb.save(self.path)
        with self.assertRaises(ValueError):
            self.add()
        self.assertEqual(len(history(self.db, "sen", "d1")), 1)

    def test_word(self):
        doc = Document()
        doc.add_heading("Thanh toán", 1)
        doc.add_paragraph("Hạn mức 100.000 VND")
        table = doc.add_table(rows=2, cols=1)
        table.cell(0, 0).text = "Email"
        table.cell(1, 0).text = "a@example.org"
        self.path = self.root / "in.docx"
        doc.save(self.path)
        self.assertEqual(self.add()["chunks"], 2)
        payload = str(authorized(self.db, "sen", "finance"))
        self.assertIn("Thanh toán", payload)
        self.assertIn("[EMAIL]", payload)
        self.assertIn("100000 VND", payload)

    def test_mixed_pdf_ocr(self):
        self.path = self.root / "mixed.pdf"
        pdf = Canvas(str(self.path), pagesize=(600, 200))
        pdf.drawString(20, 80, "Invoice from 22/12/2026")
        pdf.showPage()
        pdf.drawImage(ImageReader(receipt()), 5, 10, width=590, height=150)
        pdf.save()
        self.assertEqual(self.add()["state"], "pending")
        data = review(self.db, "sen", "d1", 1)
        self.assertEqual(data[0]["text"], "Invoice from 2026-12-22")
        self.assertIsNone(data[0]["ocr"])
        self.assertTrue(any("1250000" in c["text"] and c["ocr"] for c in data[1:]))
        self.assertFalse(authorized(self.db, "sen", "finance"))
        review(self.db, "sen", "d1", 1, approve=True)
        self.assertIn("p2/OCR", str(authorized(self.db, "sen", "finance")))

    def test_photo_review_and_stale(self):
        self.add()
        self.path = self.root / "receipt.png"
        receipt().save(self.path)
        self.assertEqual(self.add()["state"], "pending")
        self.assertFalse(authorized(self.db, "sen", "finance"))
        self.add(["sales"])
        with self.assertRaises(ValueError):
            review(self.db, "sen", "d1", 2, approve=True)
        self.assertEqual(self.add(["sales"])["status"], "unchanged")

    def test_demo(self):
        r = demo()
        self.assertEqual(len(r["embedding"]), 2)
        self.assertAlmostEqual(r["results"][0]["cosine"], 1)
        self.assertTrue(all(n == 0.5 for n in r["sparse"].values()))
        self.assertEqual(similarities("ngoàitừvựng", ["báo cáo"])[1][0], 0)

    @unittest.skipUnless(shutil.which("textutil") or shutil.which("soffice"), "Thiếu bộ chuyển DOC")
    def test_legacy_word(self):
        doc = Document()
        doc.add_paragraph("Invoice account")
        doc.save(self.root / "d.docx")
        if shutil.which("textutil"):
            args = ["textutil", "-convert", "doc", str(self.root / "d.docx")]
        else:
            args = ["soffice", "-env:UserInstallation=" + (self.root / "lo").as_uri(),
                    "--headless", "--convert-to", "doc", "--outdir", str(self.root), str(self.root / "d.docx")]
        subprocess.run(args, timeout=60, check=True, capture_output=True)
        data = (self.root / "d.doc").read_bytes()
        self.assertIn("Invoice", str(chunks(read(data, ".doc", legacy=True))))

    def test_legacy_excel(self):
        # Minimal BIFF2 worksheet with two LABEL records.
        def record(code, data):
            return struct.pack("<HH", code, len(data)) + data
        data = record(9, struct.pack("<HH", 2, 16))
        for n, label in enumerate((b"Name", b"Invoice")):
            data += record(4, struct.pack("<HHBBBB", n, 0, 0, 0, 0, len(label)) + label)
        data += record(10, b"")
        with self.assertRaises(ValueError):
            list(read(data, ".xls"))
        self.assertIn("Invoice", str(chunks(read(data, ".xls", legacy=True))))
