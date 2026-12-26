"""Hỏi số liệu CRM (V4) trên dòng lệnh. Phiên (tenant, vai trò) lấy từ token do crm_auth.py cấp.

Token đọc từ biến môi trường LOCALQA_CRM_TOKEN hoặc từ tệp (--token-file), không nhận trên dòng
lệnh để khỏi lộ trong lịch sử shell. Câu hỏi định nghĩa được chuyển sang RAG V1 trên
demo_business/rag (trích nguyên văn có dẫn nguồn).

  python3 crm_auth.py issue --tenant an-phu --role sales > ~/.localqa/sales.crm-token
  python3 crm_ask.py --token-file ~/.localqa/sales.crm-token "Tháng 11/2026 có bao nhiêu lead mới"

Mỗi câu hỏi ghi một dòng vào nhật ký truy vấn (crm_log, mặc định tenants/crm_queries.jsonl),
không ghi token và số liệu. Tắt bằng --no-log.
"""
import argparse
import json
import os
from pathlib import Path

import crm_log
from crm_router import ask
from crm_auth import AuthError, session, token_id


def rag(q):
    from app import select
    from audit import audit
    from processor import ROOT, read_docs
    from research import fit, load_scopes, rank
    folder = ROOT / 'demo_business' / 'rag'
    docs = read_docs(folder)
    weights = fit(docs, json.loads((folder / 'train.json').read_text(encoding='utf-8')))
    hits = rank(q, docs, weights, scopes=load_scopes(folder))
    return audit(select(q, hits, docs, None), hits, docs, docs)


def main():
    # R14: không nhận tên tùy chọn viết tắt ("--token" không được hiểu thành "--token-file").
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0], allow_abbrev=False)
    p.add_argument('question')
    p.add_argument('--token-file', type=Path, help='Tệp chứa token (mặc định: biến LOCALQA_CRM_TOKEN).')
    p.add_argument('--semantic', type=Path, metavar='E5_DIR',
                   help='Đề xuất chỉ số theo ngữ nghĩa khi từ điển không khớp (cần .venv-rag và Qwen).')
    p.add_argument('--log', type=Path, default=crm_log.LOG, help='Tệp nhật ký truy vấn (mặc định %(default)s).')
    p.add_argument('--no-log', action='store_true', help='Không ghi nhật ký truy vấn.')
    a = p.parse_args()
    try:
        token = a.token_file.read_text(encoding='utf-8') if a.token_file else os.environ.get('LOCALQA_CRM_TOKEN', '')
    except (OSError, UnicodeDecodeError):
        # Không in đường dẫn hay nội dung: người dùng có thể đã gõ nhầm token vào chỗ tên tệp.
        raise SystemExit('Không đọc được tệp token.') from None
    try:
        s = session(token)
    except AuthError as e:
        if not a.no_log:
            crm_log.record(a.question, 'auth_error', token_id(token), path=a.log)
        raise SystemExit(f'Không mở được phiên: {e}')
    proposer = None
    if a.semantic:
        from crm_semantic import load
        proposer = load(a.semantic)
    trace = {}
    kind, text = ask(s, a.question, proposer, trace)
    if not a.no_log:
        crm_log.record(a.question, kind, token_id(token), s, trace.get('call') if kind == 'tool' else None,
                       trace.get('semantic'), path=a.log)
    if kind == 'rag':
        text = rag(a.question)
    print(text)


if __name__ == '__main__':
    main()
