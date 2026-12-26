"""Chụp, so sánh và khôi phục trạng thái RAG giữa các vòng nâng cấp.

Ảnh chụp chứa code retriever, dữ liệu nguồn, train, eval, tài liệu kết quả đánh giá và
trọng số .localqa_weights.json, kèm SHA-256 từng tệp trong manifest.json. Khôi phục chép
lại đúng từng byte, rồi huấn luyện lại trong bộ nhớ để xác nhận trọng số khớp dữ liệu.
history/snapshots/ chứa bản sao dữ liệu nguồn nên đã nằm trong .gitignore.
Nhật ký vòng nâng cấp nằm ở docs/lich-su-phat-trien.md.

  python3 history.py list
  python3 history.py snapshot r2-ten-vong --note "Mục tiêu ngắn"
  python3 history.py diff r1-eval-cong-so          # khác gì so với hiện tại
  python3 history.py restore r0-truoc-nang-cap --dry-run
  python3 history.py restore r0-truoc-nang-cap     # tự chụp pre-restore-* trước
  python3 history.py restore r0-... --force        # bắt buộc nếu sẽ xóa tệp trong kho dữ liệu
"""
import argparse, hashlib, json, re, shutil, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORE = ROOT / 'history' / 'snapshots'
TRACKED = [
    'app.py', 'audit.py', 'processor.py', 'research.py', 'evaluate_rag.py', 'test_local.py',
    'compare_retrievers.py', 'semantic.py', 'experiments/**/*.py',
    'crm_tools.py', 'crm_router.py', 'crm_ask.py', 'evaluate_tools.py', 'test_v4.py', 'docs/v4-cong-cu.md',
    'crm_auth.py', 'crm_tenants.py', 'tenants/*.sql', 'crm_semantic.py', 'crm_log.py',
    # R14: cổng chấp nhận, tài liệu, cấu hình đi cùng code, để restore không trộn accept mới với code cũ.
    'accept_v1.py', 'README.md', '.gitignore', 'docs/*.md', '.claude/agents/*.md', '.github/workflows/*.yml',
    'tests_processor/*.py',
    'train.json', 'eval/*.json', 'data/**/*.md', 'data/**/*.txt',
    'demo_business/rag/*.json', 'demo_business/rag/**/*.md', 'demo_business/rag/**/*.txt',
    'docs/danh-gia.md', 'data/.localqa_weights.json', 'demo_business/rag/.localqa_weights.json',
]
# (kho, train, eval) — giống cách accept_v1.py gọi evaluate_rag.py
CORPORA = [('data', 'train.json', 'eval/rag_eval.json'),
           ('demo_business/rag', 'demo_business/rag/train.json', 'demo_business/rag/eval.json')]
NAME = re.compile(r'[a-z0-9][a-z0-9._-]{0,63}')

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def tracked(root):
    out = set()
    for pattern in TRACKED:
        out |= {p for p in root.glob(pattern) if p.is_file() and not p.is_symlink()}
    return {str(p.relative_to(root)): p for p in sorted(out)}

def manifest(name):
    path = STORE / name / 'manifest.json'
    if not NAME.fullmatch(name) or not path.exists():
        raise SystemExit(f'Không có ảnh chụp: {name}')
    return json.loads(path.read_text(encoding='utf-8'))

def snapshot(name, note, source=ROOT):
    if not NAME.fullmatch(name):
        raise SystemExit('Tên chỉ gồm chữ thường, số, dấu . _ - (tối đa 64 ký tự).')
    dest = STORE / name
    if dest.exists():
        raise SystemExit(f'Ảnh chụp đã tồn tại: {name}. Chọn tên khác, không ghi đè.')
    files = tracked(source)
    for rel, p in files.items():
        (dest / 'files' / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest / 'files' / rel)
    data = dict(name=name, note=note, created=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                files={rel: sha(p) for rel, p in files.items()})
    (dest / 'manifest.json').write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'Đã chụp {name}: {len(files)} tệp')

def changes(m):
    now = {rel: sha(p) for rel, p in tracked(ROOT).items()}
    old = m['files']
    return ([r for r in old if r not in now], [r for r in now if r not in old],
            [r for r in old if r in now and now[r] != old[r]])

def diff(name):
    missing, extra, changed = changes(manifest(name))
    for label, rows in (('Chỉ có trong ảnh chụp', missing), ('Chỉ có hiện tại', extra), ('Khác nội dung', changed)):
        for r in rows:
            print(f'  {label}: {r}')
    if not (missing or extra or changed):
        print('  Giống hệt ảnh chụp.')

CHECK = '''
import json, sys
from pathlib import Path
from processor import read_docs
from research import fit
bad = []
for d, t in json.loads(sys.argv[1]):
    saved = Path(d, '.localqa_weights.json')
    if not saved.exists():
        continue
    w = json.loads(saved.read_text())
    f = fit(read_docs(Path(d).resolve()), json.loads(Path(t).read_text(encoding='utf-8')))
    if set(w) != set(f) or any(set(w[k]) != set(f[k]) or any(abs(w[k][x] - f[k][x]) > 1e-9 for x in f[k]) for k in f):
        bad.append(d)
print(json.dumps(bad))
'''

def verify_weights():
    """Retrain in a fresh interpreter (restored code) and compare with the restored weights."""
    out = subprocess.run([sys.executable, '-B', '-c', CHECK, json.dumps([(d, t) for d, t, _ in CORPORA])],
                         cwd=ROOT, check=True, capture_output=True, text=True).stdout
    return json.loads(out)

DATA_DIRS = ('data/', 'demo_business/rag/')

def restore(name, dry_run, force=False):
    m = manifest(name)
    missing, extra, changed = changes(m)
    print(f'Khôi phục {name}: ghi lại {len(missing) + len(changed)} tệp, xóa {len(extra)} tệp')
    for r in missing + changed:
        print(f'  ghi  {r}')
    for r in extra:
        print(f'  xóa  {r}')
    if dry_run:
        return
    # A file in a corpus that the snapshot lacks is usually new data someone added after
    # the snapshot. Deleting it silently loses work, so it needs an explicit --force.
    new_data = [r for r in extra if r.startswith(DATA_DIRS) and not r.endswith('.json')]
    if new_data and not force:
        raise SystemExit('Dừng: khôi phục sẽ xóa tệp dữ liệu không có trong ảnh chụp: '
                         + ', '.join(new_data) + '. Chạy lại với --force nếu đúng ý.')
    if missing or extra or changed:
        auto, n = 'pre-restore-' + datetime.now().strftime('%Y%m%d-%H%M%S'), 1
        while (STORE / auto).exists():
            auto, n = f"{auto.split('.')[0]}.{n}", n + 1
        snapshot(auto, f'Tự chụp trước khi khôi phục {name}')
    src = STORE / name / 'files'
    for r in missing + changed:
        (ROOT / r).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / r, ROOT / r)
    for r in extra:
        (ROOT / r).unlink()
    bad = [r for r, v in m['files'].items() if sha(ROOT / r) != v]
    if bad:
        raise SystemExit(f'Tệp khôi phục không khớp manifest: {bad}')
    stale = verify_weights()
    if stale:
        print(f'Cảnh báo: trọng số không khớp dữ liệu ở {stale}. Chạy evaluate_rag.py --save-weights.')
    print(f'Đã khôi phục {name}; mọi tệp khớp SHA-256 trong manifest.')

def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('list')
    s = sub.add_parser('snapshot'); s.add_argument('name'); s.add_argument('--note', default='')
    s.add_argument('--source', type=Path, default=ROOT, help=argparse.SUPPRESS)
    d = sub.add_parser('diff'); d.add_argument('name')
    r = sub.add_parser('restore'); r.add_argument('name'); r.add_argument('--dry-run', action='store_true')
    r.add_argument('--force', action='store_true', help='Cho phép xóa tệp dữ liệu nguồn không có trong ảnh chụp')
    a = parser.parse_args()
    if a.action == 'list':
        for p in sorted(STORE.glob('*/manifest.json')):
            m = json.loads(p.read_text(encoding='utf-8'))
            print(f"{m['name']:<36} {m['created']}  {len(m['files'])} tệp  {m['note']}")
    elif a.action == 'snapshot':
        snapshot(a.name, a.note, a.source.resolve())
    elif a.action == 'diff':
        diff(a.name)
    else:
        restore(a.name, a.dry_run, a.force)

if __name__ == '__main__':
    main()
