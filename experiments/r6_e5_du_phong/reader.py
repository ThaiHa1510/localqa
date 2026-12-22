"""Bước 2 (.venv, mlx): Qwen + LoRA đọc ứng viên, trả 'refuse' | 'conflict' | số thứ tự đoạn.
Dùng: reader.py IN.json OUT.json"""
import json, os, sys
from pathlib import Path
ROOTP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOTP / 'lora'))
os.environ['HF_HUB_OFFLINE'] = '1'
from prompt import messages, clean_output, citations, REFUSAL, CONFLICT_PREFIX
from mlx_lm import generate, load

src, dst = sys.argv[1:]
data = json.loads(Path(src).read_text(encoding='utf-8'))
model, tok = load('mlx-community/Qwen3-4B-Instruct-2507-4bit', adapter_path=str(ROOTP / 'adapters/localqa-v2'))
for r in data['rows']:
    if not r['cand']:
        r['reader'] = dict(text='', verdict='refuse')
        continue
    sources = [(c['label'], c['text']) for c in r['cand']]
    prompt = tok.apply_chat_template(messages(r['item']['question'], sources), tokenize=False, add_generation_prompt=True)
    text = clean_output(generate(model, tok, prompt=prompt, max_tokens=200, verbose=False))
    cites = [n for n in citations(text) if 1 <= n <= len(sources)]
    if text.startswith(REFUSAL) or not cites:
        verdict = 'refuse'
    elif text.startswith(CONFLICT_PREFIX) or 'đối chiếu' in text:
        verdict = 'conflict'
    else:
        verdict = cites[0]
    r['reader'] = dict(text=text, verdict=verdict)
Path(dst).write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
print(dst, len(data['rows']))
