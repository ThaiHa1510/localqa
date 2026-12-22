"""Local administrative writes and role-filtered retrieval. Caller supplies trusted identity."""
import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from .normalize import chunks
from .readers import CAP, read

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents(
 tenant TEXT NOT NULL, doc_id TEXT NOT NULL, version INTEGER NOT NULL,
 digest TEXT NOT NULL, recipe TEXT NOT NULL, roles TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('pending','ready')),
 created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, approved TEXT, payload TEXT NOT NULL,
 PRIMARY KEY(tenant,doc_id,version)
);
CREATE INDEX IF NOT EXISTS content_idx ON documents(tenant,digest);
CREATE TABLE IF NOT EXISTS rag_grants(
 digest TEXT PRIMARY KEY, tenant TEXT NOT NULL, role TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rag_vectors(
 tenant TEXT NOT NULL, chunk TEXT NOT NULL, encoder TEXT NOT NULL,
 body_hash TEXT NOT NULL, vector BLOB NOT NULL,
 PRIMARY KEY(tenant,chunk,encoder)
);
CREATE TRIGGER IF NOT EXISTS invalidate_rag AFTER INSERT ON documents
BEGIN
 DELETE FROM rag_vectors WHERE tenant=NEW.tenant
 AND substr(chunk,1,length(NEW.doc_id)+2)=NEW.doc_id||'@v';
END;
CREATE VIEW IF NOT EXISTS latest AS
 SELECT d.* FROM documents d WHERE NOT EXISTS (
 SELECT 1 FROM documents n WHERE n.tenant=d.tenant AND n.doc_id=d.doc_id
 AND n.version>d.version);
"""


def key(s):
    if not isinstance(s, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", s):
        raise ValueError("ID và vai trò cần 1–64 ký tự A-Z, a-z, 0-9, _ hoặc -.")
    return s


@contextmanager
def database(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.executescript(SCHEMA)
        yield db
    finally:
        db.close()


def ingest(db, path, tenant, doc_id, roles, *, legacy=False, force_ocr=False):
    key(tenant)
    key(doc_id)
    if not roles or isinstance(roles, str):
        raise ValueError("Cần danh sách vai trò đọc.")
    acl = json.dumps(sorted({key(role) for role in roles}))
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Cần tệp thường.")
    with path.open("rb") as f:
        data = f.read(CAP + 1)
    ext = path.suffix.lower()
    digest = hashlib.sha256(data).hexdigest()
    recipe = f"v2/{ext}/force={int(force_ocr)}"
    records = chunks(read(data, ext, legacy=legacy, force_ocr=force_ocr))
    state = "pending" if any(c["ocr"] is not None for c in records) else "ready"
    payload = json.dumps(records, ensure_ascii=False)
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT * FROM latest WHERE tenant=? AND doc_id=?", (tenant, doc_id)).fetchone()
        duplicate = db.execute("SELECT doc_id FROM latest WHERE tenant=? AND digest=? AND doc_id<>?",
                               (tenant, digest, doc_id)).fetchone()
        if duplicate:
            raise ValueError("Nội dung trùng trong cùng tenant. Dùng lại doc-id đã nhập.")
        if old and (old["digest"], old["roles"], old["recipe"], old["payload"]) == (digest, acl, recipe, payload):
            return dict(status="unchanged", version=old["version"], state=old["state"])
        version = old["version"] + 1 if old else 1
        db.execute("""INSERT INTO documents(tenant,doc_id,version,digest,recipe,roles,state,payload)
                      VALUES(?,?,?,?,?,?,?,?)""", (tenant, doc_id, version, digest, recipe, acl, state, payload))
    return dict(status="created", version=version, state=state, chunks=len(records),
                pii=sorted({p for c in records for p in c["pii"]}))


def history(db, tenant, doc_id):
    return [dict(r, roles=json.loads(r["roles"])) for r in db.execute("""SELECT version, digest, recipe, roles, state, created, approved
            FROM documents WHERE tenant=? AND doc_id=? ORDER BY version DESC""", (key(tenant), key(doc_id)))]


def review(db, tenant, doc_id, version, approve=False):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT * FROM latest WHERE tenant=? AND doc_id=? AND version=?
                         AND state='pending'""", (key(tenant), key(doc_id), version)).fetchone()
        if not row:
            raise ValueError("Phiên bản không còn chờ duyệt hoặc đã bị thay thế.")
        if not approve:
            return json.loads(row["payload"])
        db.execute("""UPDATE documents SET state='ready',approved=CURRENT_TIMESTAMP
                   WHERE tenant=? AND doc_id=? AND version=?""", (tenant, doc_id, version))
    return dict(state="ready", version=version)


def authorized(db, tenant, role):
    # Select the latest version FIRST. Do not fall back to a previous grant.
    rows = db.execute("""SELECT doc_id, version, payload FROM latest
          WHERE tenant=? AND state='ready'
          AND EXISTS (SELECT 1 FROM json_each(latest.roles) WHERE value=?)
          ORDER BY doc_id""", (key(tenant), key(role)))
    docs = {}
    for r in rows:
        for n, chunk in enumerate(json.loads(r["payload"]), 1):
            ref = f"{r['doc_id']}@v{r['version']}/{chunk['loc']}"
            text = " · ".join(filter(None, [chunk["section"], chunk["text"]]))
            docs[f"{ref}/{n}"] = (ref, n, text)
    return docs


def search(db, tenant, role, query, lsa=False):
    from research import rank
    from audit import audit
    from .normalize import clean
    query = clean(query)[0]
    docs = authorized(db, tenant, role)
    hits = rank(query, docs, {})
    if lsa and len(hits) > 1:
        from .vectors import similarities
        keys = list(docs)
        _, scores = similarities(query, [docs[k][2] for k in keys])
        by_key = dict(zip(keys, scores))
        hits.sort(key=by_key.get, reverse=True)
    return audit([1] if hits else [], hits, docs, authorized(db, tenant, role))
