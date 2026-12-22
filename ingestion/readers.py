"""Yield (source locator, business heading, text, OCR confidence or None)."""
import csv
import io
import re
import shutil
import subprocess
import tempfile
import zipfile
from datetime import date, datetime
from pathlib import Path

CAP = 25 * 1024 * 1024
TITLE = re.compile(r"^(?:#{1,6}\s+|(?:điều|mục|chương|phần)\s+[\dIVX]+\b|"
                   r"(?:h[oó][aá] đơn|phiếu thu|phiếu chi|đơn hàng|hợp đồng)\b)", re.I)


def paragraphs(numbered, prefix="", section=""):
    buffer = []
    start = 0
    for n, raw in numbered:
        line = raw.strip()
        title = TITLE.match(line) and len(line) <= 180
        if buffer and (not line or title or len("\n".join(buffer)) + len(line) > 850):
            yield f"{prefix}L{start}", section, "\n".join(buffer), None
            buffer = []
        if title:
            section = line.lstrip("# ").strip()
        if line and not (title and line.startswith("#")):
            if not buffer:
                start = n
            buffer.append(line)
    if buffer:
        yield f"{prefix}L{start}", section, "\n".join(buffer), None


def field(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == datetime.min.time() else value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return " ".join(str(value).replace("|", " ").replace(";", " ").split())


def table(rows, label, section=""):
    header = None
    for n, row in rows:
        if len(row) > 256 or n > 50000:
            raise ValueError("Bảng quá lớn.")
        values = [field(v) for v in row]
        if not any(values):
            continue
        if header is None:
            header = values
            if not all(header) or len(set(h.casefold() for h in header)) != len(header):
                raise ValueError("Tên cột trống hoặc trùng.")
            continue
        if len(header) != len(values):
            raise ValueError(f"Sai số cột tại {label} R{n}.")
        parts = []
        for k, v in zip(header, values):
            if not v:
                continue
            currency = re.search(r"\b(VND|VNĐ|USD|EUR)\b", k, re.I)
            if currency and re.fullmatch(r"[+-]?\d+(?:[.,]\d+)*", v):
                v += " " + currency[1]
            parts.append(f"{k}: {v}")
        yield f"{label} R{n}", section, " | ".join(parts), None


def office(data, ext):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files = z.infolist()
        if len(files) > 5000 or sum(f.file_size for f in files) > 100_000_000:
            raise ValueError("Gói Office quá lớn.")
    if ext == ".docx":
        from docx import Document
        from docx.table import Table
        section = ""
        for i, block in enumerate(Document(io.BytesIO(data)).iter_inner_content(), 1):
            if isinstance(block, Table):
                rows = ([c.text for c in row.cells] for row in block.rows)
                yield from table(enumerate(rows, 1), f"B{i}", section)
            else:
                body = block.text.strip()
                if block.style.name.startswith(("Heading", "Title")) or TITLE.match(body):
                    section = body
                elif body:
                    yield f"P{i}", section, body, None
    else:
        import openpyxl
        book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, keep_links=False)
        try:
            for i, sheet in enumerate(book.worksheets, 1):
                if sheet.sheet_state != "visible":
                    continue
                if (sheet.max_column or 0) > 256 or (sheet.max_row or 0) > 50000:
                    raise ValueError("Sheet quá lớn.")

                def rows():
                    for n, cells in enumerate(sheet.iter_rows(), 1):
                        if any(c.data_type in ("f", "e") for c in cells):
                            raise ValueError(f"Sheet {i} dòng {n} có công thức hoặc lỗi. Xuất bản giá trị trước.")
                        yield n, [c.value for c in cells]

                yield from table(rows(), f"S{i}", sheet.title)
        finally:
            book.close()


def convert(data, ext):
    if ext == ".xls":
        import xlrd
        book = xlrd.open_workbook(file_contents=data, on_demand=True, logfile=io.StringIO())
        try:
            for i in range(book.nsheets):
                sheet = book.sheet_by_index(i)
                if sheet.visibility:
                    continue
                if sheet.ncols > 256 or sheet.nrows > 50000:
                    raise ValueError("Sheet quá lớn.")
                def value(cell):
                    if cell.ctype == xlrd.XL_CELL_DATE:
                        return xlrd.xldate_as_datetime(cell.value, book.datemode)
                    if cell.ctype == xlrd.XL_CELL_ERROR:
                        raise ValueError("Có ô lỗi trong XLS.")
                    if cell.ctype == xlrd.XL_CELL_NUMBER and cell.value.is_integer():
                        return int(cell.value)
                    return cell.value
                rows = ((n+1, [value(c) for c in sheet.row(n)]) for n in range(sheet.nrows))
                yield from table(rows, f"S{i+1}", sheet.name)
                book.unload_sheet(i)
        finally:
            book.release_resources()
        return
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder / ("input" + ext)
        source.write_bytes(data)
        out = source.with_suffix(".docx")
        if shutil.which("textutil"):
            args = ["textutil", "-convert", "docx", "-output", str(out), str(source)]
        else:
            args = ["soffice", "-env:UserInstallation=" + (folder / "profile").as_uri(),
                    "--headless", "--convert-to", "docx", "--outdir", tmp, str(source)]
        subprocess.run(args, timeout=60, check=True, capture_output=True)
        if not out.exists() or out.stat().st_size > CAP:
            raise ValueError("Lỗi chuyển đổi Office.")
        yield from office(out.read_bytes(), ".docx")


def scan(image, prefix):
    from .ocr import lines
    for i, (line, score) in enumerate(lines(image), 1):
        yield f"{prefix}OCR{i}", "Chứng từ", line, score


def pdf(data, force):
    import pypdfium2 as pdfium
    with pdfium.PdfDocument(data) as doc:
        if len(doc) > 150:
            raise ValueError("PDF quá 150 trang.")
        for i in range(len(doc)):
            page = doc[i]
            try:
                prefix = f"p{i+1}/"
                textpage = page.get_textpage()
                try:
                    body = textpage.get_text_bounded().strip()
                finally:
                    textpage.close()
                if body and not force:
                    yield from paragraphs(enumerate(body.splitlines(), 1), prefix)
                else:
                    if page.get_width() * page.get_height() * 4 > 20_000_000:
                        raise ValueError("Trang PDF quá lớn để OCR.")
                    bitmap = page.render(scale=2)
                    try:
                        yield from scan(bitmap.to_pil(), prefix)
                    finally:
                        bitmap.close()
            finally:
                page.close()


def read(data, ext, *, legacy=False, force_ocr=False):
    if len(data) > CAP:
        raise ValueError("Tệp vượt 25 MiB.")
    if ext in (".md", ".txt"):
        yield from paragraphs(enumerate(data.decode("utf-8-sig").splitlines(), 1))
    elif ext == ".csv":
        text = data.decode("utf-8-sig")
        try:
            dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        yield from table(enumerate(csv.reader(io.StringIO(text, newline=""), dialect, strict=True), 1), "CSV")
    elif ext in (".xlsx", ".docx"):
        yield from office(data, ext)
    elif ext in (".doc", ".xls") and legacy:
        yield from convert(data, ext)
    elif ext == ".pdf":
        yield from pdf(data, force_ocr)
    elif ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff"):
        from PIL import Image
        with Image.open(io.BytesIO(data)) as image:
            for i in range(min(getattr(image, "n_frames", 1), 151)):
                if i >= 150:
                    raise ValueError("Ảnh quá 150 trang.")
                image.seek(i)
                yield from scan(image, f"p{i+1}/")
    else:
        raise ValueError("Không hỗ trợ định dạng này. DOC/XLS cần --legacy-office.")
