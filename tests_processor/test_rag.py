from contextlib import closing
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import numpy as np

from evaluate_v3 import fixtures, evaluate, ROOT
from ingestion.store import database, ingest, authorized
from rag.api import server, grant, revoke
from rag.encoding import CRM, vectors, E5
from rag.generation import ollama, parse_draft
from rag.retrieval import rrf
from rag.service import ask


class RAG(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "index.sqlite3"
        scope = database(self.path)
        self.db = scope.__enter__()
        self.addCleanup(scope.__exit__, None, None, None)
        fixtures(self.db)

    def query(self, q, **kwargs):
        return ask(self.db, "sen", "finance", q, **kwargs)

    def write(self, text, doc="extra", tenant="sen", roles=("finance",)):
        path = self.root / "file.md"
        path.write_text(text, encoding="utf8")
        return ingest(self.db, path, tenant, doc, roles)

    def test_eval(self):
        row = evaluate(self.db, "hybrid")
        self.assertEqual(row["check"], [])
        self.assertEqual(row["mrr"], 1.0)
        self.assertEqual(row["rejected"], 10)

    def test_independent_branches(self):
        self.assertEqual(self.query("Khách trả chậm", mode="keyword")["status"], "insufficient")
        r = self.query("Khách trả chậm", explain=True)
        self.assertIn("HD-101", r["answer"])
        self.assertEqual(r["ranking"][0]["lexical"], 0)
        self.assertGreater(r["ranking"][0]["cosine"], 0)
        self.assertEqual(self.query("HD-101", mode="semantic")["status"], "insufficient")
        self.assertIn("HD-101", self.query("HD-101")["answer"])
        self.assertEqual(rrf(["a", "a", "b"], ["b", "x"])[0][0], "b")

    def test_denied_before_retrieval_and_model(self):
        self.write("Công nợ quá hạn SECRET", tenant="outside")
        self.write("Công nợ quá hạn PRIVATE", roles=("board",))
        seen = []
        def inspect(q, sources):
            seen.extend(sources)
            return [1]
        self.query("Khách trả chậm", generator=inspect)
        self.assertEqual(len(seen), 1)
        self.assertNotIn("@example", str(seen))
        self.assertNotIn("SECRET", str(seen))
        self.assertNotIn("PRIVATE", str(seen))
        for scope in (("sen","guest"), ("abc","finance")):
            r = ask(self.db, *scope, "HD-101", generator=inspect, explain=True)
            self.assertEqual(r["sources"], [])
            self.assertNotIn("ranking", r)
        self.assertEqual(len(seen), 1)

    def test_change_during_inference(self):
        def change(q, s):
            ingest(self.db, ROOT/"examples/processor/cong-no.csv", "sen", "hd", ["board"])
            return [1]
        r = self.query("Khách trả chậm", generator=change)
        self.assertEqual(r["status"], "changed")
        self.assertNotIn("HD-101", str(r))
        self.assertFalse(self.query("HD-101")["sources"])

    def test_conflicts(self):
        self.write("Mã hóa đơn: HD-101 | Tổng tiền: 999999 VND | Trạng thái: Đã thanh toán")
        r = self.query("HD-101 quá hạn")
        self.assertEqual(r["status"], "conflict")
        self.assertNotIn("1250000", str(r))
        self.assertEqual(len(r["sources"]), 2)

    def test_ocr_pending_never_indexed(self):
        from tests_processor.test_processor import receipt
        p = self.root / "file.png"
        receipt().save(p)
        ingest(self.db, p, "sen", "hd", ["finance"])
        self.assertFalse(self.query("HD-101")["sources"])
        self.assertNotIn("OCR", str(authorized(self.db,"sen","finance")))

    def test_boundaries(self):
        for q in ("HD-102 công nợ quá hạn", "HD-101 đã trả tiền", "HD-101 chưa quá hạn",
                  "HD-101 thuế", "HD-101 tiền phạt", "HD-101 email", "HD-101 23/12/2026",
                  "Tổng tiền HD-101 và HD-102", "Hóa đơn chưa thanh toán"):
            with self.subTest(q=q):
                self.assertFalse(self.query(q)["sources"])
        self.assertEqual(self.query("Tổng công nợ quá hạn")["status"],"use_sql")

    def test_cache_invalidation(self):
        def index(enc):
            return vectors(self.db, "sen", authorized(self.db, "sen", "finance"), enc)[1]
        self.assertEqual(index(CRM()),9)
        self.assertEqual(index(CRM()),0)
        other = CRM()
        other.revision = "new"
        self.assertEqual(index(other),9)
        self.write("Hóa đơn mới HD-800", doc="hd")
        self.assertEqual(index(CRM()),1)
        self.assertNotIn("hd@v1", str([r[0] for r in self.db.execute("SELECT chunk FROM rag_vectors")]))

    def test_neural_interface(self):
        class MockEncoder:
            revision, dim, threshold = "test-model", 2, 0.8
            def encode(self, texts, query=False):
                return np.array([[1, 0] if query or "vận chuyển" in t else [0, 1] for t in texts])
        result = self.query("tra tuyến đường", encoder=MockEncoder())
        self.assertIn("vận chuyển", result["answer"])
        with self.assertRaises(FileNotFoundError):
            E5(self.root / "missing")
        # Unsupported invoice attributes are excluded before asking the encoder.
        cached = [r[0] for r in self.db.execute("SELECT chunk FROM rag_vectors WHERE encoder='test-model'")]
        self.assertEqual(len(cached),7)
        self.assertTrue(all(k.startswith("policy@v1/") for k in cached))

    def test_no_arbitrary_model_text(self):
        for ids in ([True], [-1], [20], [0], "1", None, [1, "2"]):
            self.assertEqual(self.query("HD-101", generator=lambda q,s: ids)["status"], "invalid_model_output")
        self.assertEqual(self.query("HD-101", generator=lambda q,s: [])["status"], "insufficient")
        self.assertEqual(parse_draft("Đúng 20 VND [1]", [("a","Đúng 20 VND")]),[1])
        with self.assertRaises(ValueError):
            parse_draft("Đúng 200 VND [1]", [("a","Đúng 20 VND")])

    @patch("rag.generation.local_request")
    def test_model_rejections(self, request):
        model = ollama("Qwen:latest")
        with self.assertRaises(ValueError):
            ollama("any:cloud")
        request.return_value = {"details":{"format":"gguf"}, "remote_host":"example"}
        self.assertEqual(self.query("HD-101",generator=model)["status"],"model_unavailable")
        self.assertEqual(request.call_count, 1)
        request.side_effect = [{"details":{"format":"gguf"}}, {"done":True,
                              "message":{"content":json.dumps({"id":1,"quote":"HD-101 có bao nhiêu tiền?"})}}]
        self.assertEqual(self.query("HD-101",generator=model)["status"],"invalid_model_output")

    def test_api(self):
        out = self.root / "access.rag-token"
        auth = grant(self.db, "sen", "finance", out)
        self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        token = out.read_text().strip()
        self.assertNotIn(token, "".join(self.db.iterdump()))
        self.assertRaises(FileExistsError, grant, self.db, "sen","finance",out)
        with server(self.path, 0) as httpd:
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            def post(data, credential=token):
                with closing(http.client.HTTPConnection(*httpd.server_address, timeout=5)) as client:
                    client.request("POST","/v1/ask",json.dumps(data),
                                   {"Content-Type":"application/json","Authorization":"Bearer "+credential})
                    res = client.getresponse()
                    return res.status, json.loads(res.read())
            try:
                q = {"query":"Khách trả chậm"}
                self.assertEqual(post(q, "bad")[0], 401)
                for k in ("tenant","role","db","model","sql"):
                    self.assertEqual(post(dict(q, **{k:"x"}))[0],400)
                self.assertIn("HD-101",post(q)[1]["answer"])
                self.assertEqual(self.db.execute("SELECT COUNT(*) FROM rag_vectors").fetchone()[0],0)
                revoke(self.db, auth["grant_id"])
                self.assertEqual(post(q)[0],401)
            finally:
                httpd.shutdown()
                thread.join(timeout=3)
