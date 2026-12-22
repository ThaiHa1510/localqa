"""Bước 1 (.venv-rag): ứng viên E5 top-K đã qua cổng số/phủ định của V1, kèm kết quả V1.
Dùng: candidates.py OUT.json CORPUS TRAIN FILE [FILE ...]"""
import json, sys
from pathlib import Path
ROOTP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOTP))
from processor import read_docs
from rag.encoding import E5, unit
from research import rank, fit, features, terms, NEGATION, asks_period_value, RECURRING

K = 3
out, corpus, train, *files = sys.argv[1:]
enc = E5(str(ROOTP / 'models/multilingual-e5-small'))
docs = read_docs(ROOTP / corpus)
keys = list(docs)
M = unit(enc, [docs[k][2] for k in keys])
words = {k: terms(docs[k][2]) for k in keys}
w = fit(docs, json.loads((ROOTP / train).read_text(encoding='utf-8')))
rows = []
for f in files:
    for it in json.loads((ROOTP / f).read_text(encoding='utf-8')):
        q = it['question']
        nums = {t for t in features(q) if t.isdigit() or t == NEGATION}
        s = M @ unit(enc, [q], query=True)[0]
        cand = sorted(((float(s[i]), keys[i]) for i in range(len(keys)) if nums <= words[keys[i]]), reverse=True)[:K]
        if cand and asks_period_value(q) and not RECURRING.search(docs[cand[0][1]][2]):
            cand = []
        g = [k for k in keys if it.get('expect', 'answer') == 'answer'
             and docs[k][0] == it['source'] and it['quote'] in docs[k][2]]
        rows.append(dict(file=f, item=it, v1=rank(q, docs, w), gold=g,
                         cand=[dict(key=k, cos=round(c, 4), label=f'{docs[k][0]}:{docs[k][1]}', text=docs[k][2]) for c, k in cand]))
Path(out).write_text(json.dumps(dict(corpus=corpus, rows=rows), ensure_ascii=False), encoding='utf-8')
print(out, len(rows))
