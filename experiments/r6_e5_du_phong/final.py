"""Bước 3 (python thường): quy tắc R6 đã chốt, chấm bằng evaluate_rag.outcome.
V1 đầy đủ trước; chỉ khi rank() rỗng mới dùng E5: reader phải chọn đoạn E5 top-1,
model gốc kiểm chứng CÓ, rồi audit cùng các đoạn liên quan (research.related).
Dùng: final.py CORPUS TRAIN READ_V.json [-v]"""
import json, sys
from collections import Counter
from pathlib import Path
ROOTP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOTP))
from processor import read_docs
from research import rank, fit, features, terms, related, NEGATION
from app import select
from audit import audit
from evaluate_rag import outcome, first_citation
REFUSAL = 'Chưa đủ bằng chứng.'

corpus, train, path, *flags = sys.argv[1:]
docs = read_docs(ROOTP / corpus)
w = fit(docs, json.loads((ROOTP / train).read_text(encoding='utf-8')))

def fallback(r):
    v = r['reader']['verdict']
    if v != 1 or not r.get('verify', {}).get('base'):
        return REFUSAL
    q = r['item']['question']; x = features(q)
    nums = {t for t in x if t.isdigit() or t == NEGATION}
    eligible = {k: t for k, (_, _, s) in docs.items() for t in [terms(s)] if nums <= t}
    hits = related(x, [r['cand'][0]['key']], docs, eligible)
    return audit([1], hits, docs, docs)

by_file = {}
for r in json.load(open(path, encoding='utf-8'))['rows']:
    by_file.setdefault(r['file'], []).append(r)
for f, rs in by_file.items():
    stats = {n: Counter() for n in ('V1', 'R6')}
    for r in rs:
        it = r['item']; want = it.get('expect', 'answer'); q = it['question']
        hits = rank(q, docs, w)
        v1 = audit(select(q, hits, docs, None), hits, docs, docs)
        for name, text in (('V1', v1), ('R6', v1 if hits else fallback(r))):
            got = outcome(text); s = stats[name]; s[want] += 1
            if want == 'answer':
                src, body = first_citation(text)
                ok = got == 'answer' and src == it['source'] and it['quote'] in body
                s['answer_ok'] += ok; s['wrong'] += got == 'answer' and not ok
            else:
                ok = got == want
                s[want + '_ok'] += ok; s['wrong'] += got == 'answer'
            if '-v' in flags and name == 'R6' and not ok:
                print(f'   ✗ [{want}→{got}] {q} | {text.splitlines()[0][:90]}')
    print(f'== {f}')
    for name, s in stats.items():
        print(f'   {name:<4} tìm đúng {s["answer_ok"]}/{s["answer"]} · trả nhầm {s["wrong"]} · '
              f'từ chối đúng {s["refuse_ok"]}/{s["refuse"]} · mâu thuẫn {s["conflict_ok"]}/{s["conflict"]}')
