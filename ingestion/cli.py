import argparse
import json
import os
import sys
from .store import database, history, ingest, review, search


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="LocalQA Processor & RAG V3")
    sub = parser.add_subparsers(dest="action", required=True)
    from rag.cli import register, dispatch
    register(sub)
    example = sub.add_parser("demo", help="Token, vector thưa và embedding LSA")
    example.add_argument("--tokenizer", help="Đường dẫn tokenizer.json có sẵn trên máy")
    for action in ("ingest", "search", "history", "preview", "approve"):
        p = sub.add_parser(action)
        p.add_argument("--db", default="processor.sqlite3")
        p.add_argument("--tenant", required=True)
        if action == "search":
            p.add_argument("query")
            p.add_argument("--role", required=True)
            p.add_argument("--lsa", action="store_true", help="Sắp xếp lại các đoạn đạt ngưỡng bằng LSA")
        else:
            p.add_argument("--doc-id", required=True)
        if action == "ingest":
            p.add_argument("file")
            p.add_argument("--roles", required=True, help="Các vai trò đọc, phân tách bằng dấu phẩy")
            p.add_argument("--legacy-office", action="store_true", help="Đọc tệp DOC/XLS tin cậy")
            p.add_argument("--force-ocr", action="store_true", help="OCR tất cả các trang PDF")
        if action in ("preview", "approve"):
            p.add_argument("--version", required=True, type=int)
    a = parser.parse_args()
    try:
        if a.action in ("ask", "index", "serve", "grant", "revoke"):
            result = dispatch(a)
        elif a.action == "demo":
            from .vectors import demo
            result = demo(a.tokenizer)
        else:
            with database(a.db) as db:
                if a.action == "search":
                    result = search(db, a.tenant, a.role, a.query, a.lsa)
                elif a.action == "ingest":
                    result = ingest(db, a.file, a.tenant, a.doc_id, [s.strip() for s in a.roles.split(",")],
                                    legacy=a.legacy_office, force_ocr=a.force_ocr)
                elif a.action == "history":
                    result = history(db, a.tenant, a.doc_id)
                else:
                    result = review(db, a.tenant, a.doc_id, a.version, approve=a.action == "approve")
    except (ValueError, RuntimeError, ImportError, OSError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return sys.exit(2)
    except Exception as exc:
        print(f"Không thể xử lý tệp hoặc kho dữ liệu ({type(exc).__name__}).", file=sys.stderr)
        return sys.exit(2)
    print(result if isinstance(result, str) else json.dumps(result, indent=2, ensure_ascii=False))
