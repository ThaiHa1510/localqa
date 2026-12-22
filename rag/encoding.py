"""Two independent local encoders. No model download or network fallback."""
import hashlib
import json
import re
import unicodedata
from pathlib import Path

RAW = Path(__file__).with_name("concepts.json").read_bytes()
GROUPS = json.loads(RAW)


def norm(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


ALIASES = {norm(v): group for group, values in GROUPS.items() for v in values}
PATTERN = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(v) for v in sorted(ALIASES, key=len, reverse=True)) + r")(?!\w)")


def concepts(text):
    return {ALIASES[m[0]] for m in PATTERN.finditer(norm(text))}


class CRM:
    revision = "concepts-v1:" + hashlib.sha256(RAW).hexdigest()
    dim = len(GROUPS)
    threshold = 0.35

    def encode(self, texts, query=False):
        import numpy as np
        groups = [concepts(t) for t in texts]
        return np.array([[float(k in row) for k in GROUPS] for row in groups], dtype="float32")


class E5:
    """multilingual-e5-small via a trusted, immutable local snapshot."""
    threshold = 0.82

    def __init__(self, folder):
        import os
        root = Path(folder).expanduser().resolve(strict=True)
        if not (root / "config.json").is_file() or not (root / "tokenizer.json").is_file():
            raise ValueError("Thiếu snapshot E5 cục bộ.")
        os.environ["HF_HUB_OFFLINE"] = os.environ["TRANSFORMERS_OFFLINE"] = "1"
        from sentence_transformers import SentenceTransformer
        fingerprint = hashlib.sha256(b"e5-prefix-mean-v1")
        for file in sorted(p for p in root.rglob("*") if p.is_file()):
            fingerprint.update(file.relative_to(root).as_posix().encode())
            with file.open("rb") as f:
                for data in iter(lambda: f.read(1024*1024), b""):
                    fingerprint.update(data)
        self.revision = "e5:" + fingerprint.hexdigest()
        self.model = SentenceTransformer(str(root), device="cpu", local_files_only=True,
                                         trust_remote_code=False)
        self.dim = self.model.get_sentence_embedding_dimension()
        if self.dim != 384:
            raise ValueError("Cần multilingual-e5-small 384 chiều.")

    def encode(self, texts, query=False):
        inputs = [("query: " if query else "passage: ") + text for text in texts]
        ceiling = min(512, self.model.max_seq_length)
        if any(len(ids) > ceiling for ids in self.model.tokenizer(inputs, truncation=False)["input_ids"]):
            raise ValueError("Đoạn vượt cửa sổ E5. Chia ngắn trước khi lập chỉ mục.")
        return self.model.encode(inputs, normalize_embeddings=True, convert_to_numpy=True,
                                 show_progress_bar=False, batch_size=16)


def unit(encoder, texts, query=False):
    import numpy as np
    arr = np.asarray(encoder.encode(texts, query=query), dtype="<f4")
    if arr.shape != (len(texts), encoder.dim) or not np.isfinite(arr).all():
        raise ValueError("Vector không hợp lệ.")
    lengths = np.linalg.norm(arr, axis=1, keepdims=True)
    return np.divide(arr, lengths, out=np.zeros_like(arr), where=lengths > 1e-10)


def vectors(db, tenant, docs, encoder, persist=True):
    """Read only authorized keys. Store normalized vectors, never the original text."""
    import numpy as np
    result = np.zeros((len(docs), encoder.dim), dtype="<f4")
    missing = []
    for i, (chunk, (_, _, text)) in enumerate(docs.items()):
        digest = hashlib.sha256(text.encode()).hexdigest()
        row = db.execute("""SELECT vector FROM rag_vectors WHERE tenant=? AND chunk=?
                          AND encoder=? AND body_hash=?""", (tenant, chunk, encoder.revision, digest)).fetchone()
        if row and len(row[0]) == 4 * encoder.dim:
            v = np.frombuffer(row[0], dtype="<f4")
            if np.isfinite(v).all() and np.linalg.norm(v) <= 1.0001:
                result[i] = v
                continue
        missing.append((i, chunk, digest, text))
    for start in range(0, len(missing), 64):
        batch = missing[start:start+64]
        result[[r[0] for r in batch]] = unit(encoder, [r[3] for r in batch])
    if missing and persist:
        with db:
            db.execute("BEGIN IMMEDIATE")
            for i, chunk, digest, _ in missing:
                doc_id, version = chunk.split("/", 1)[0].rsplit("@v", 1)
                db.execute("""INSERT OR REPLACE INTO rag_vectors
                            SELECT tenant,?,?,?,? FROM latest
                            WHERE tenant=? AND doc_id=? AND version=? AND state='ready'""",
                           (chunk, encoder.revision, digest, result[i].tobytes(), tenant, doc_id, int(version)))
    return result, len(missing)
