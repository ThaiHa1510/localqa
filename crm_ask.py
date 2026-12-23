"""Hỏi số liệu CRM (V4) trên dòng lệnh. Phiên (tenant, vai trò) lấy từ token do crm_auth.py cấp.

Token đọc từ biến môi trường LOCALQA_CRM_TOKEN hoặc từ tệp (--token-file), không nhận trên dòng
lệnh để khỏi lộ trong lịch sử shell. Câu hỏi định nghĩa được chuyển sang RAG V1 trên
demo_business/rag (trích nguyên văn có dẫn nguồn).

  python3 crm_auth.py issue --tenant an-phu --role sales > ~/.localqa/sales.crm-token
  python3 crm_ask.py --token-file ~/.localqa/sales.crm-token "Tháng 11/2026 có bao nhiêu lead mới"
"""
import argparse
import json
import os
from pathlib import Path

from crm_router import ask
from crm_auth import AuthError, session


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
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('question')
    p.add_argument('--token-file', type=Path, help='Tệp chứa token (mặc định: biến LOCALQA_CRM_TOKEN).')
    p.add_argument('--semantic', type=Path, metavar='E5_DIR',
                   help='Đề xuất chỉ số theo ngữ nghĩa khi từ điển không khớp (cần .venv-rag và Qwen).')
    a = p.parse_args()
    token = a.token_file.read_text(encoding='utf-8') if a.token_file else os.environ.get('LOCALQA_CRM_TOKEN', '')
    try:
        s = session(token)
    except AuthError as e:
        raise SystemExit(f'Không mở được phiên: {e}')
    proposer = None
    if a.semantic:
        from crm_semantic import load
        proposer = load(a.semantic)
    kind, text = ask(s, a.question, proposer)
    if kind == 'rag':
        text = rag(a.question)
    print(text)


if __name__ == '__main__':
    main()
