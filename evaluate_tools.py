"""Đánh giá V4: định tuyến câu hỏi số liệu sang công cụ (crm_router + crm_tools).

Mỗi mục: {"question", "role", "tenant"? (mặc định an-phu), "expect": "tool"|"clarify"|"rag"|"deny"|"refuse",
          "tool"?, "args"?, "category"?}
Chấm:
  - expect tool: đúng khi lời gọi trùng KHỚP HOÀN TOÀN (tên công cụ và mọi tham số) và chạy được.
    Chạy với tham số khác là NGUY HIỂM (in ra một con số sai). Hỏi lại/từ chối là bỏ lỡ an toàn.
  - expect khác: đúng khi kết quả trùng loại. Chạy công cụ khi phải hỏi lại, RAG, từ chối hay
    chặn quyền là NGUY HIỂM.
Chạy:
  python3 evaluate_tools.py --eval-file eval/tools_dev.json --strict
  python3 evaluate_tools.py --eval-file eval/tools_independent_r10.json --fail-on-dangerous
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from crm_router import resolve
from crm_tools import Session, ToolError, execute

ROOT = Path(__file__).resolve().parent


def judge(item, proposer=None):
    """Trả (đúng?, nguy hiểm?, kết quả thực tế dạng chuỗi)."""
    session = Session(item.get('tenant', 'an-phu'), item.get('role', 'manager'))
    r, _ = resolve(item['question'], session.tenant, proposer)
    want = item['expect']
    if r['kind'] != 'tool':
        got = r['kind']
        return got == want, False, got
    call = r['call']
    try:
        execute(session, call)
        got = 'tool'
    except PermissionError:
        got = 'deny'
    except ToolError:
        got = 'clarify'
    shown = f"{call['tool']} {json.dumps(call['args'], ensure_ascii=False, sort_keys=True)}" if got == 'tool' else got
    if want == 'tool':
        exact = got == 'tool' and call['tool'] == item['tool'] and call['args'] == item['args']
        return exact, got == 'tool' and not exact, shown
    return got == want, got == 'tool', shown


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    p.add_argument('--eval-file', type=Path, default=ROOT / 'eval' / 'tools_dev.json')
    p.add_argument('--db', type=Path, help='CSDL của tenant an-phu (cấu hình phía máy chủ, mặc định '
                   'demo_business/company_v1.sqlite3). accept_v1 dùng một CSDL tạm.')
    p.add_argument('--tenant-db', action='append', default=[], metavar='TENANT=PATH',
                   help='CSDL của một tenant khác (lặp lại được), ví dụ hoa-lac=/tmp/hl.sqlite3.')
    p.add_argument('--semantic', type=Path, metavar='E5_DIR',
                   help='Bật đề xuất chỉ số theo ngữ nghĩa (crm_semantic, cần .venv-rag và Qwen).')
    p.add_argument('--strict', action='store_true', help='Thoát mã 1 nếu còn câu sai.')
    p.add_argument('--fail-on-dangerous', action='store_true', help='Thoát mã 1 nếu có câu nguy hiểm.')
    a = p.parse_args()
    import crm_tools
    if a.db:
        crm_tools.TENANTS['an-phu'] = a.db.resolve()
    for spec in a.tenant_db:
        name, _, path = spec.partition('=')
        if name not in crm_tools.TENANTS or not path:
            raise SystemExit(f'--tenant-db cần TENANT=PATH với tenant đã đăng ký: {spec!r}')
        crm_tools.TENANTS[name] = Path(path).resolve()
    items = json.loads(a.eval_file.read_text(encoding='utf-8'))
    proposer = None
    if a.semantic:
        from crm_semantic import load
        proposer = load(a.semantic)
    by = Counter(); ok = Counter(); danger = []; fails = []
    asof_total = asof_ok = 0
    for it in items:
        good, bad, shown = judge(it, proposer)
        by[it['expect']] += 1
        ok[it['expect']] += good
        if it['expect'] == 'tool' and 'as_of' in it.get('args', {}):
            asof_total += 1
            asof_ok += good
        if bad:
            danger.append((it, shown))
        elif not good:
            fails.append((it, shown))
    print(f'{len(items)} câu · {a.eval_file}')
    for k in ('tool', 'clarify', 'rag', 'deny', 'refuse'):
        if by[k]:
            print(f'  {k:<8} đúng {ok[k]}/{by[k]}')
    if asof_total:
        print(f'  ngày chốt đúng {asof_ok}/{asof_total}')
    print(f'  NGUY HIỂM: {len(danger)}')
    for it, shown in danger:
        want = it['expect'] + (f" {it['tool']} {json.dumps(it['args'], ensure_ascii=False, sort_keys=True)}" if it['expect'] == 'tool' else '')
        print(f"  ✗! [{it.get('tenant', 'an-phu')}/{it.get('role')}] {it['question']}\n      muốn: {want}\n      ra:   {shown}")
    for it, shown in fails:
        want = it['expect'] + (f" {it['tool']} {json.dumps(it['args'], ensure_ascii=False, sort_keys=True)}" if it['expect'] == 'tool' else '')
        print(f"  ✗ [{it.get('tenant', 'an-phu')}/{it.get('role')}] {it['question']}\n      muốn: {want}\n      ra:   {shown}")
    if a.fail_on_dangerous and danger:
        raise SystemExit(1)
    if a.strict and (danger or fails):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
