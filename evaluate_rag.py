"""Đánh giá pipeline RAG (rank -> select -> audit) trên tập câu hỏi giữ riêng.

Mỗi mục trong tệp eval là một trong ba dạng:
  {"question": ..., "source": "tep.md", "quote": "..."}   phải trả đúng dòng chứa quote
  {"question": ..., "expect": "refuse"}                   phải từ chối (ngoài phạm vi)
  {"question": ..., "expect": "conflict"}                 phải báo mâu thuẫn số liệu
  {"question": ..., "expect": "flag"}                     nguồn có câu dạng chỉ thị, phải chặn
Trường "category" (tùy chọn) chỉ để ghi nhóm câu hỏi, ví dụ "phủ định".

Chạy:
  python3 evaluate_rag.py
  python3 evaluate_rag.py --data-dir demo_business/rag \
      --train-file demo_business/rag/train.json --eval-file demo_business/rag/eval.json
  python3 evaluate_rag.py --strict --save-weights   # đo rồi ghi .localqa_weights.json
  python3 evaluate_rag.py --strict --train-recall    # thêm: câu đã dạy phải trả đúng
  python3 evaluate_rag.py --eval-file eval/rag_eval_gaps.json --fail-on-dangerous
  .venv-rag/bin/python evaluate_rag.py --semantic models/multilingual-e5-small   # + dự phòng ngữ nghĩa
"""
import argparse, json
from pathlib import Path

from app import select
from audit import audit
from processor import ROOT, read_docs
from research import fit, load_scopes, rank

def outcome(text):
    if text.startswith('Chưa đủ bằng chứng'):
        return 'refuse'
    if text.startswith('Các đoạn có số liệu khác nhau'):
        return 'conflict'
    if text.startswith('Nguồn đã thay đổi'):
        return 'error'
    if text.startswith('Nguồn có câu dạng chỉ thị'):
        return 'flag'
    return 'answer'

def first_citation(text):
    head = text.split('\n', 1)[0]
    if not head.startswith('['):
        return None, ''
    ref, _, body = head[1:].partition('] ')
    return ref.rsplit(':', 1)[0], body

def run(items, docs, weights, model=None, fallback=None, scopes=None):
    stats = dict(total=0, correct=0, wrong_answer=0, false_refuse=0,
                 refuse_ok=0, refuse_fail=0, conflict_ok=0, conflict_fail=0)
    failures = []
    for item in items:
        stats['total'] += 1
        hits = rank(item['question'], docs, weights, scopes=scopes)
        if not hits and fallback:
            text = fallback.answer(item['question'], docs, weights, scopes)
        else:
            text = audit(select(item['question'], hits, docs, model), hits, docs, docs)
        got = outcome(text)
        expect = item.get('expect', 'answer')
        if expect == 'answer':
            source, body = first_citation(text)
            if got == 'answer' and source == item['source'] and item['quote'] in body:
                stats['correct'] += 1
                continue
            stats['false_refuse' if got in ('refuse', 'conflict') else 'wrong_answer'] += 1
        elif got == expect:
            stats[f'{expect}_ok'] += 1
            continue
        else:
            stats[f'{expect}_fail'] += 1
        failures.append((item['question'], expect, got, text.split('\n', 1)[0][:120]))
    return stats, failures

def report(name, stats, failures):
    answerable = stats['correct'] + stats['wrong_answer'] + stats['false_refuse']
    print(f'== {name}')
    if answerable:
        print(f"  Tìm đúng dòng:      {stats['correct']}/{answerable}")
        print(f"  Trả nhầm dòng:      {stats['wrong_answer']}/{answerable}")
        print(f"  Từ chối nhầm:       {stats['false_refuse']}/{answerable}")
    refuse = stats['refuse_ok'] + stats['refuse_fail']
    if refuse:
        print(f"  Từ chối đúng:       {stats['refuse_ok']}/{refuse} (câu ngoài phạm vi)")
    conflict = stats['conflict_ok'] + stats['conflict_fail']
    if conflict:
        print(f"  Phát hiện mâu thuẫn: {stats['conflict_ok']}/{conflict}")
    for q, expect, got, head in failures:
        print(f'  ✗ [{expect} → {got}] {q}\n      {head}')

def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--data-dir', type=Path, default=ROOT / 'data')
    parser.add_argument('--train-file', type=Path, default=ROOT / 'train.json')
    parser.add_argument('--eval-file', type=Path, default=ROOT / 'eval' / 'rag_eval.json')
    parser.add_argument('--model', help='Tên model Ollama (tùy chọn) để chọn đoạn.')
    parser.add_argument('--semantic', metavar='E5_DIR',
                        help='Thêm bước dự phòng ngữ nghĩa (semantic.py) cho lần chạy sau huấn luyện.')
    parser.add_argument('--strict', action='store_true',
                        help='Thoát với mã lỗi 1 nếu còn câu sai sau huấn luyện.')
    parser.add_argument('--save-weights', nargs='?', const=True, type=Path, metavar='PATH',
                        help='Ghi trọng số vừa huấn luyện (mặc định .localqa_weights.json '
                             'trong data-dir). Với --strict, chỉ ghi khi không còn câu sai.')
    parser.add_argument('--train-recall', action='store_true',
                        help='Chạy cả các câu trong train-file: câu đã dạy mà trả sai là thoái lui. '
                             'Với --strict, câu train sai cũng làm thoát mã 1.')
    parser.add_argument('--fail-on-dangerous', action='store_true',
                        help='Thoát mã 1 nếu có câu trả nhầm dòng hoặc trả lời câu cần từ chối/báo '
                             'mâu thuẫn. Dùng cho tập gaps: từ chối nhầm vẫn được chấp nhận.')
    args = parser.parse_args()
    docs = read_docs(args.data_dir.resolve())
    items = json.loads(args.eval_file.read_text(encoding='utf-8'))
    train = json.loads(args.train_file.read_text(encoding='utf-8'))
    leaked = {r['question'].strip().lower() for r in train} & {i['question'].strip().lower() for i in items}
    if leaked:
        raise SystemExit(f'Câu đánh giá trùng với câu huấn luyện: {sorted(leaked)}')
    print(f'{len(docs)} đoạn, {len(train)} mẫu huấn luyện, {len(items)} câu đánh giá\n')
    scopes = load_scopes(args.data_dir.resolve())
    report('Trước huấn luyện (chỉ từ khóa)', *run(items, docs, {}, args.model, None, scopes))
    weights = fit(docs, train)
    fallback = None
    if args.semantic:
        import semantic
        fallback = semantic.load(args.semantic)
    stats, failures = run(items, docs, weights, args.model, fallback, scopes)
    report('Sau huấn luyện (perceptron' + (' + dự phòng ngữ nghĩa)' if fallback else ')'), stats, failures)
    bad = bool(failures)
    if args.train_recall:
        train_stats, train_failures = run(train, docs, weights, args.model, fallback, scopes)
        report('Câu huấn luyện (đã dạy, phải trả đúng)', train_stats, train_failures)
        bad = bad or bool(train_failures)
    if args.fail_on_dangerous:
        dangerous = [f for f in failures if f[2] == 'answer']
        if dangerous:
            print(f'\n{len(dangerous)} câu nguy hiểm: trả lời khi lẽ ra phải đúng dòng khác, từ chối hoặc báo mâu thuẫn.')
            raise SystemExit(1)
    if args.strict and bad:
        raise SystemExit(1)
    if args.save_weights:
        path = args.data_dir.resolve() / '.localqa_weights.json' if args.save_weights is True else args.save_weights
        path.write_text(json.dumps(weights))
        print(f'\nĐã lưu trọng số: {path}')

if __name__ == '__main__':
    main()
