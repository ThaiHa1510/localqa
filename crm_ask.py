"""Hỏi số liệu CRM (V4) trên dòng lệnh. Bản thử nghiệm: phiên lấy từ tham số dòng lệnh.

Khi triển khai thật, tenant và role phải đến từ phiên đăng nhập đã xác thực (docs/roadmap.md,
P0 mục 3), không từ tham số người dùng tự gõ. Câu hỏi định nghĩa được chuyển sang RAG V1 trên
demo_business/rag (trích nguyên văn có dẫn nguồn).

  python3 crm_ask.py --role sales "Tháng 11/2026 có bao nhiêu lead mới"
  python3 crm_ask.py --role finance "Nợ quá hạn tháng 12/2026 chốt 2026-12-20"
  python3 crm_ask.py --role sales "Tỷ lệ thắng cohort là gì"
"""
import argparse
import json

from crm_router import ask
from crm_tools import ROLES, TENANTS, Session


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
    p.add_argument('--role', required=True, choices=sorted(ROLES))
    p.add_argument('--tenant', default='an-phu', choices=sorted(TENANTS))
    a = p.parse_args()
    kind, text = ask(Session(a.tenant, a.role), a.question)
    if kind == 'rag':
        text = rag(a.question)
    print(text)


if __name__ == '__main__':
    main()
