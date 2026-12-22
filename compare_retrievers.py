"""So sánh retriever V1 (research.rank + perceptron) với V3 (rag.retrieval) trên cùng câu hỏi.

Cả hai nhận CÙNG một tập đoạn theo dòng (processor.read_docs) và được chấm bằng CÙNG
evaluate_rag.outcome, nên kết quả chỉ khác nhau ở bước tìm và quyết định:
  V1  rank -> select (lấy tối đa 5) -> audit                 như app.py không có --model
  V3  retrieve -> use_sql / conflict() -> audit([1])         như rag.service.ask không có model
V3 không có bước học từ train.json. Đường ống đầy đủ của V3 (ingest, chia khối 900 ký tự,
quyền đọc) không được đo ở đây.

Chế độ semantic/hybrid của V3 cần numpy, nên hãy chạy bằng môi trường Processor V2:
  .venv-processor/bin/python compare_retrievers.py --eval-file eval/independent_r4.json
  .venv-processor/bin/python compare_retrievers.py --data-dir demo_business/rag \\
      --train-file demo_business/rag/train.json --eval-file demo_business/rag/eval_independent_r4.json
  ... --e5 ĐƯỜNG/DẪN/multilingual-e5-small     # thêm bộ mã hóa E5 nếu có bản cục bộ
  ... --top1                                   # chỉ đo xếp hạng: đoạn đứng đầu có đúng nguồn không
E5 cần sentence-transformers: dùng .venv-rag (xem docs/danh-gia.md).
"""
import argparse, json, re
from pathlib import Path

from app import select
from audit import audit
from evaluate_rag import first_citation, outcome
from processor import ROOT, read_docs
from research import fit, rank

SQL = re.compile(r"\b(tổng cộng|tổng số|tổng tiền|tổng doanh thu|bình quân|trung bình|cộng tất cả"
                 r"|bao nhiêu hóa đơn|tổng công nợ)\b", re.I)


def v1(weights):
    def answer(q, docs, _db):
        hits = rank(q, docs, weights)
        return audit(select(q, hits, docs, None), hits, docs, docs)
    return answer


def v3(mode, encoder=None):
    from rag.retrieval import retrieve, ID
    from rag.service import conflict
    from lora.prompt import REFUSAL

    def answer(q, docs, db):
        if len(set(ID.findall(q.casefold()))) != 1 and SQL.search(q):
            return REFUSAL                                   # rag.service: use_sql
        hits = [c['key'] for c in retrieve(db, 'eval', q, docs, mode, encoder, None, persist=False)]
        if not hits:
            return REFUSAL
        if conflict(hits, docs):
            return 'Các đoạn có số liệu khác nhau. Cần đối chiếu thủ công.'
        return audit([1], hits, docs, docs)
    return answer


def score(items, docs, answer, db):
    s = dict(found=0, wrong=0, false_refuse=0, answerable=0, refuse_ok=0, refuse=0,
             conflict_ok=0, conflict=0)
    fails = []
    for it in items:
        text = answer(it['question'], docs, db)
        got, want = outcome(text), it.get('expect', 'answer')
        if want == 'answer':
            s['answerable'] += 1
            src, body = first_citation(text)
            if got == 'answer' and src == it['source'] and it['quote'] in body:
                s['found'] += 1
                continue
            s['false_refuse' if got in ('refuse', 'conflict') else 'wrong'] += 1
        else:
            s[want] += 1
            if got == want:
                s[f'{want}_ok'] += 1
                continue
        fails.append((want, got, it['question'], text.split('\n', 1)[0][:90]))
    return s, fails


def top1(items, docs, weights, encoders):
    """Đo riêng bước xếp hạng, bỏ mọi cổng quyết định: đoạn có cosine cao nhất (trên mọi
    đoạn, không qua bộ lọc eligible) hoặc đoạn đầu của V1 có chứa câu trích chuẩn không."""
    from rag.encoding import unit
    keys = list(docs)
    asked = [it for it in items if it.get('expect', 'answer') == 'answer']
    gold = [{k for k in keys if docs[k][0] == it['source'] and it['quote'] in docs[k][2]} for it in asked]
    hits = {'V1 + perceptron (sau cổng)': sum(bool(h) and h[0] in g for it, g in zip(asked, gold)
                                              for h in [rank(it['question'], docs, weights)])}
    for name, enc in encoders:
        if enc is None:
            continue
        matrix = unit(enc, [docs[k][2] for k in keys])
        q = unit(enc, [it['question'] for it in asked], query=True)
        hits[f'{name} cosine'] = sum(keys[int((matrix @ v).argmax())] in g for v, g in zip(q, gold))
    for name, n in hits.items():
        print(f'  top-1 {name:<28} {n}/{len(asked)}')


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--data-dir', type=Path, default=ROOT / 'data')
    p.add_argument('--train-file', type=Path, default=ROOT / 'train.json')
    p.add_argument('--eval-file', type=Path, required=True)
    p.add_argument('--e5', help='Thư mục snapshot multilingual-e5-small cục bộ (tùy chọn).')
    p.add_argument('--modes', default='keyword,semantic,hybrid')
    p.add_argument('--top1', action='store_true', help='Chỉ đo xếp hạng top-1, không chấm câu trả lời.')
    p.add_argument('-v', '--verbose', action='store_true')
    a = p.parse_args()
    docs = read_docs(a.data_dir.resolve())
    items = json.loads(a.eval_file.read_text(encoding='utf-8'))
    weights = fit(docs, json.loads(a.train_file.read_text(encoding='utf-8')))
    systems = [('V1 từ khóa (chưa học)', v1({})), ('V1 + perceptron', v1(weights))]
    encoders = [('CRM', None)]
    if a.e5:
        from rag.encoding import E5
        encoders.append(('E5', E5(a.e5)))
    if a.top1:
        print(f'{len(docs)} đoạn · {a.eval_file}')
        return top1(items, docs, weights, encoders)
    for mode in a.modes.split(','):
        for name, enc in (encoders[:1] if mode == 'keyword' else encoders):
            systems.append((f'V3 {mode}' + ('' if mode == 'keyword' else f' ({name})'), v3(mode, enc)))
    from ingestion.store import database
    print(f'{len(docs)} đoạn · {len(items)} câu · {a.eval_file}')
    print(f"{'Hệ thống':<26} {'Tìm đúng':>9} {'Trả nhầm':>9} {'Từ chối nhầm':>13} {'Từ chối đúng':>13} {'Mâu thuẫn':>10}")
    with database(':memory:') as db:
        for name, fn in systems:
            s, fails = score(items, docs, fn, db)
            print(f"{name:<26} {s['found']:>4}/{s['answerable']:<4} {s['wrong']:>9} {s['false_refuse']:>13} "
                  f"{s['refuse_ok']:>7}/{s['refuse']:<5} {s['conflict_ok']:>5}/{s['conflict']:<4}")
            if a.verbose:
                for want, got, q, head in fails:
                    print(f'    ✗ [{want} → {got}] {q}\n        {head}')


if __name__ == '__main__':
    main()
