"""Loopback read-only API. Admins manage opaque credentials separately via the CLI."""
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
from contextlib import closing

from ingestion.store import key
from .service import ask


def grant(db, tenant, role, path):
    key(tenant)
    key(role)
    token = secrets.token_urlsafe(32)
    digest = sha256(token.encode()).hexdigest()
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "w") as f:
            f.write(token + "\n")
        with db:
            db.execute("INSERT INTO rag_grants VALUES(?,?,?)", (digest, tenant, role))
    except Exception:
        Path(path).unlink(missing_ok=True)
        raise
    return {"grant_id":digest, "tenant":tenant, "role":role}


def revoke(db, grant_id):
    with db:
        count = db.execute("DELETE FROM rag_grants WHERE digest=?", (grant_id,)).rowcount
    return {"removed":count}


def server(path, port, **options):
    uri = Path(path).resolve(strict=True).as_uri() + "?mode=ro"

    class Handler(BaseHTTPRequestHandler):
        timeout = 15

        def log_message(self, *args):
            pass

        def send_json(self, status, data):
            blob = json.dumps(data, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(blob)))
            self.end_headers()
            self.wfile.write(blob)

        def do_POST(self):
            if self.path != "/v1/ask":
                return self.send_json(404, {"error":"not_found"})
            header = self.headers.get("Authorization", "")
            if not re.fullmatch(r"Bearer [A-Za-z0-9_-]{43}", header):
                return self.send_json(401, {"error":"unauthorized"})
            digest = sha256(header[7:].encode()).hexdigest()
            try:
                with closing(sqlite3.connect(uri, uri=True)) as db:
                    db.row_factory = sqlite3.Row
                    def identity():
                        row = db.execute("SELECT tenant,role FROM rag_grants WHERE digest=?", (digest,)).fetchone()
                        return tuple(row) if row else None

                    scope = identity()
                    if not scope:
                        return self.send_json(401, {"error":"unauthorized"})
                    size = int(self.headers.get("Content-Length","0"))
                    if (not 0 < size <= 8192 or self.headers.get_content_type() != "application/json"
                            or self.headers.get("Transfer-Encoding")):
                        return self.send_json(400, {"error":"invalid_request"})
                    body = json.loads(self.rfile.read(size))
                    if not isinstance(body, dict) or set(body) != {"query"}:
                        return self.send_json(400, {"error":"query_only"})
                    result = ask(db, *scope, body["query"], persist=False, valid=lambda: identity()==scope,
                                 **options)
                    if identity() != scope:
                        return self.send_json(401, {"error":"unauthorized"})
                    return self.send_json(200, result)
            except (ValueError, UnicodeError, RecursionError):
                return self.send_json(400, {"error":"invalid_request"})
            except Exception:
                return self.send_json(503, {"error":"unavailable"})

    return HTTPServer(("127.0.0.1", port), Handler)
