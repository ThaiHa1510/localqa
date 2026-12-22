"""Kiểm tra dữ liệu LoRA trước khi huấn luyện.

    python3 lora/validate_dataset.py lora/data          # kiểm tra train/valid/test + rò rỉ
    python3 lora/validate_dataset.py lora/data/train.jsonl

Dừng với mã lỗi nếu: sai cấu trúc messages, nội dung rỗng, trùng mẫu, câu trả lời
trích mã nguồn không tồn tại hoặc có con số không xuất hiện trong SOURCES, hay một
prompt của valid/test cũng nằm trong train.
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prompt import REFUSAL, citations, numbers, source_count  # noqa: E402

def check_file(path):
    rows, errors, prompts = 0, [], set()
    refusals = 0
    for line_no, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        rows += 1
        where = f'{path.name}:{line_no}'
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            errors.append(f'{where} JSON lỗi: {e}')
            continue
        msgs = row.get('messages') if isinstance(row, dict) else None
        if set(row) != {'messages'} or not isinstance(msgs, list):
            errors.append(f'{where} phải có đúng một khóa "messages"')
            continue
        if [m.get('role') for m in msgs] != ['system', 'user', 'assistant']:
            errors.append(f'{where} vai trò phải là system, user, assistant')
            continue
        if not all(isinstance(m.get('content'), str) and m['content'].strip() for m in msgs):
            errors.append(f'{where} nội dung rỗng')
            continue
        user, answer = msgs[1]['content'], msgs[2]['content']
        if '\\n' in user:
            errors.append(f'{where} có chuỗi "\\\\n" thay vì xuống dòng thật')
        if user in prompts:
            errors.append(f'{where} trùng prompt trong cùng tệp')
        prompts.add(user)
        n = source_count(user)
        bad = [c for c in citations(answer) if not 1 <= c <= n]
        if bad:
            errors.append(f'{where} trích nguồn không tồn tại {bad} (có {n} nguồn)')
        invented = [x for x in numbers(answer) if x not in user]
        if invented:
            errors.append(f'{where} câu trả lời có số không nằm trong SOURCES: {invented}')
        refusals += answer == REFUSAL
    return rows, refusals, prompts, errors

def main():
    target = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent / 'data')
    files = [target / f'{s}.jsonl' for s in ('train', 'valid', 'test')] if target.is_dir() else [target]
    files = [f for f in files if f.exists()]
    if not files:
        raise SystemExit(f'Không tìm thấy tệp jsonl trong {target}')
    seen, errors = {}, []
    for f in files:
        rows, refusals, prompts, errs = check_file(f)
        errors += errs
        seen[f.stem] = prompts
        share = refusals / rows if rows else 0
        print(f'{f.name:12} {rows:4} mẫu, từ chối {refusals} ({share:.0%})')
        if rows and not 0.2 <= share <= 0.6:
            print(f'  cảnh báo: tỷ lệ từ chối {share:.0%} lệch; nên trong khoảng 20-60%')
    if target.is_dir() and 'train' not in seen:
        errors.append('thiếu train.jsonl')
    if target.is_dir() and 'valid' not in seen:
        errors.append('thiếu valid.jsonl: mlx_lm lora --train cần tập valid')
    for held in ('valid', 'test'):
        leak = seen.get('train', set()) & seen.get(held, set())
        if leak:
            errors.append(f'{len(leak)} prompt của {held} cũng có trong train (rò rỉ dữ liệu)')
    if errors:
        print('\n'.join(errors[:30]))
        raise SystemExit(f'{len(errors)} lỗi')
    print('Hợp lệ.')

if __name__ == '__main__':
    main()
