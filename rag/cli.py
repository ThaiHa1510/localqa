from ingestion.store import database, authorized
from .encoding import CRM, E5, vectors
from .generation import mlx, ollama
from .service import ask


def register(sub):
    for action in ("index", "ask", "serve", "grant", "revoke"):
        p = sub.add_parser(action)
        p.add_argument("--db", default="processor.sqlite3")
        if action in ("index", "ask", "grant"):
            p.add_argument("--tenant", required=True)
            p.add_argument("--role", required=True)
        if action == "grant":
            p.add_argument("--out", required=True, help="Tệp mới chứa token. Dùng đuôi .rag-token")
        if action == "revoke":
            p.add_argument("--grant-id", required=True)
        if action in ("index", "ask", "serve"):
            p.add_argument("--e5", help="Thư mục model multilingual-e5-small cục bộ")
        if action == "ask":
            p.add_argument("query")
            p.add_argument("--explain", action="store_true")
        if action == "serve":
            p.add_argument("--port", type=int, default=8787)
        if action in ("ask", "serve"):
            p.add_argument("--mode", choices=("keyword","semantic","hybrid"), default="hybrid")
            p.add_argument("--threshold", type=float)
            g = p.add_mutually_exclusive_group()
            g.add_argument("--ollama", metavar="MODEL")
            g.add_argument("--mlx-model", metavar="DIR")
            p.add_argument("--adapter", metavar="DIR")


def dispatch(a):
    from .api import grant, revoke, server
    if a.action in ("grant", "revoke"):
        with database(a.db) as db:
            if a.action == "grant":
                return grant(db, a.tenant, a.role, a.out)
            return revoke(db, a.grant_id)
    encoder = E5(a.e5) if a.e5 else CRM()
    if a.action == "index":
        with database(a.db) as db:
            docs = authorized(db, a.tenant, a.role)
            _, computed = vectors(db, a.tenant, docs, encoder)
            return dict(chunks=len(docs), computed=computed, cached=len(docs)-computed,
                        encoder=encoder.revision, dimensions=encoder.dim)
    if a.adapter and not a.mlx_model:
        raise ValueError("Cần --mlx-model khi dùng --adapter.")
    if a.threshold is not None and not 0 < a.threshold <= 1:
        raise ValueError("Ngưỡng cosine cần nằm trong (0,1].")
    generator = ollama(a.ollama) if a.ollama else mlx(a.mlx_model, a.adapter) if a.mlx_model else None
    opts = dict(encoder=encoder, mode=a.mode, generator=generator, threshold=a.threshold)
    if a.action == "serve":
        with server(a.db, a.port, **opts) as httpd:
            print(f"http://127.0.0.1:{httpd.server_port}/v1/ask", flush=True)
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                return {"status":"stopped"}
    with database(a.db) as db:
        return ask(db, a.tenant, a.role, a.query, explain=a.explain, **opts)
