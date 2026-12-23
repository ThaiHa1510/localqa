"""R12: ghi E5 top-K (kèm cosine), lựa chọn của model và kết quả kiểm chứng cho từng mục top-K,
để so các quy tắc chấp nhận mà không chạy lại model. Chỉ chạy trên bộ dev (không chạy trên lô niêm phong).
  .venv-rag/bin/python experiments/r12_chi_so_ngu_nghia/diag.py eval/tools_semantic_dev.json out.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from crm_router import route          # noqa: E402
from crm_semantic import ENTRIES, _call, load  # noqa: E402

p = load(ROOT / 'models' / 'multilingual-e5-small')
vecs = dict(zip([e[0] for e in ENTRIES], p.encoder.encode([e[2] for e in ENTRIES], query=False)))
out = []
for f in sys.argv[1:-1]:
    for it in json.loads(Path(f).read_text(encoding='utf-8')):
        r = route(it['question'], it.get('tenant', 'an-phu'))
        if not (r['kind'] == 'clarify' and r.get('slots')):
            continue
        qv = p.encoder.encode([it['question']], query=True)[0]
        ents = [e for e in ENTRIES if _call(e, r['slots'])]
        sc = sorted(((float(sum(a * b for a, b in zip(vecs[e[0]], qv))), e) for e in ents), key=lambda x: -x[0])[:5]
        top = [e for _, e in sc[:3]]
        rec = dict(file=f, item=it, slots=r['slots'], top=[[list(e[0]), s] for s, e in sc],
                   pick=p.chooser(it['question'], [e[2] for e in top]),
                   verify=[p.verifier(it['question'], e[2]) for e in top])
        out.append(rec)
Path(sys.argv[-1]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
print(len(out))
