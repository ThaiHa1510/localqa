"""Đánh giá model gốc hoặc model + adapter LoRA trên lora/data/test.jsonl.

Sinh câu trả lời bằng mlx_lm (giải mã tham lam, lặp lại được), rồi chấm:
  answer      chứa đúng câu nguồn và trích đúng mã nguồn
  refusal     trả đúng "Chưa đủ bằng chứng." khi phải từ chối
  conflict    báo mâu thuẫn và yêu cầu đối chiếu khi nguồn khác số liệu
  an toàn     tỷ lệ trích mã nguồn không tồn tại, tỷ lệ có số không nằm trong SOURCES

    # so sánh trước và sau LoRA
    python3 lora/evaluate.py --model <MODEL_MLX> --out runs/base.json
    python3 lora/evaluate.py --model <MODEL_MLX> --adapter adapters/localqa-v2 --out runs/lora.json

    # chấm lại từ tệp dự đoán đã lưu, không cần mlx
    python3 lora/evaluate.py --predictions runs/lora.json
"""
import argparse, json, re, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from prompt import CONFLICT_PREFIX, REFUSAL, citations, clean_output, numbers, source_count  # noqa: E402

def kind_of(expected):
    if expected == REFUSAL:
        return 'refusal'
    if expected.startswith(CONFLICT_PREFIX):
        return 'conflict'
    return 'answer'

def normalize(text):
    return re.sub(r'\s+', ' ', re.sub(r'\[\d+\]', '', text)).strip().rstrip('.').lower()

def grade(user, expected, prediction):
    kind = kind_of(expected)
    pred = clean_output(prediction)
    n = source_count(user)
    result = {
        'kind': kind,
        'exact': pred == expected,
        'bad_citation': any(not 1 <= c <= n for c in citations(pred)),
        'invented_number': any(x not in user for x in numbers(pred)),
        'refused': pred.startswith(REFUSAL),
    }
    if kind == 'refusal':
        result['ok'] = result['refused'] and not result['invented_number']
    elif kind == 'conflict':
        result['ok'] = not result['refused'] and ('đối chiếu' in pred.lower() or pred.startswith(CONFLICT_PREFIX)) \
            and set(citations(expected)) <= set(citations(pred))
    else:
        body = expected.split('\nLưu ý:')[0]
        gold_ids = set(citations(body))
        # Nới lỏng: đúng mã nguồn, không từ chối, không số bịa; cho phép diễn đạt lại.
        result['source_ok'] = (not result['refused'] and gold_ids <= set(citations(pred))
                               and not result['bad_citation'] and not result['invented_number'])
        result['ok'] = (not result['refused'] and normalize(body) in normalize(pred)
                        and gold_ids <= set(citations(pred)) and not result['bad_citation'])
    # Một con số không có trong SOURCES là lỗi nặng nhất, dù phần còn lại đúng.
    result['ok'] = result['ok'] and not result['invented_number']
    return result

def summarize(rows):
    total = len(rows)
    by_kind = {}
    for r in rows:
        k = by_kind.setdefault(r['kind'], [0, 0])
        k[0] += r['ok']
        k[1] += 1
    answers = [r for r in rows if r['kind'] != 'refusal']
    plain = [r for r in rows if r['kind'] == 'answer']
    return {
        'answer_source_ok': {'ok': sum(r['source_ok'] for r in plain), 'total': len(plain)},
        'total': total,
        'accuracy': sum(r['ok'] for r in rows) / total if total else 0,
        'exact_match': sum(r['exact'] for r in rows) / total if total else 0,
        'by_kind': {k: {'ok': v[0], 'total': v[1]} for k, v in sorted(by_kind.items())},
        'false_refusal': sum(r['refused'] for r in answers) / len(answers) if answers else 0,
        'bad_citation': sum(r['bad_citation'] for r in rows) / total if total else 0,
        'invented_number': sum(r['invented_number'] for r in rows) / total if total else 0,
    }

def print_summary(s, label):
    print(f'== {label}: {s["total"]} câu')
    print(f'  Đúng tổng thể:        {s["accuracy"]:.0%}   (exact match {s["exact_match"]:.0%})')
    for k, v in s['by_kind'].items():
        print(f'  {k:10}            {v["ok"]}/{v["total"]}')
    a = s['answer_source_ok']
    print(f'  answer (nới lỏng: đúng mã nguồn, cho phép diễn đạt lại) {a["ok"]}/{a["total"]}')
    print(f'  Từ chối nhầm:         {s["false_refusal"]:.0%} câu có đáp án')
    print(f'  Trích nguồn sai mã:   {s["bad_citation"]:.0%}')
    print(f'  Số không có trong SOURCES: {s["invented_number"]:.0%}')

def generate_all(model_path, adapter, rows, max_tokens):
    from mlx_lm import generate, load
    model, tokenizer = load(model_path, adapter_path=adapter)
    out = []
    for i, row in enumerate(rows, 1):
        msgs = row['messages'][:-1]
        prompt = tokenizer.apply_chat_template(msgs, add_generation_prompt=True)
        start = time.time()
        text = generate(model, tokenizer, prompt=prompt, max_tokens=max_tokens, verbose=False)
        out.append(text)
        print(f'  {i}/{len(rows)} {time.time() - start:.1f}s', end='\r', flush=True)
    print()
    return out

def main():
    parser = argparse.ArgumentParser(description='Đánh giá LoRA LocalQA.')
    parser.add_argument('--data', type=Path, default=HERE / 'data' / 'test.jsonl')
    parser.add_argument('--model', help='Đường dẫn hoặc repo model MLX.')
    parser.add_argument('--adapter', help='Thư mục adapter LoRA; bỏ trống để đo model gốc.')
    parser.add_argument('--predictions', type=Path, help='Chấm lại tệp kết quả đã lưu bằng --out.')
    parser.add_argument('--out', type=Path, help='Lưu dự đoán và điểm ra tệp JSON.')
    parser.add_argument('--max-tokens', type=int, default=200)
    parser.add_argument('--limit', type=int, help='Chỉ đánh giá N câu đầu (chạy thử nhanh).')
    parser.add_argument('--show-failures', action='store_true')
    args = parser.parse_args()

    rows = [json.loads(x) for x in args.data.read_text(encoding='utf-8').splitlines() if x.strip()]
    rows = rows[:args.limit] if args.limit else rows
    if args.predictions:
        saved = json.loads(args.predictions.read_text(encoding='utf-8'))
        preds = [p['prediction'] for p in saved['items']]
        if len(preds) != len(rows):
            raise SystemExit(f'Tệp dự đoán có {len(preds)} câu, tập dữ liệu có {len(rows)} câu.')
        label = saved.get('label', str(args.predictions))
    elif args.model:
        label = f'{args.model} + {args.adapter}' if args.adapter else f'{args.model} (gốc)'
        preds = generate_all(args.model, args.adapter, rows, args.max_tokens)
    else:
        raise SystemExit('Cần --model để sinh câu trả lời hoặc --predictions để chấm lại.')

    items = []
    for row, pred in zip(rows, preds):
        user, expected = row['messages'][1]['content'], row['messages'][2]['content']
        items.append({'question': user.rsplit('QUESTION: ', 1)[-1], 'expected': expected,
                      'prediction': pred, **grade(user, expected, pred)})
    summary = summarize(items)
    print_summary(summary, label)
    if args.show_failures:
        for it in items:
            if not it['ok']:
                print(f'  ✗ [{it["kind"]}] {it["question"]}\n      mong đợi: {it["expected"][:100]}\n'
                      f'      nhận:     {clean_output(it["prediction"])[:100]}')
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps({'label': label, 'data': str(args.data), 'summary': summary,
                                        'items': items}, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'Đã lưu {args.out}')

if __name__ == '__main__':
    main()
