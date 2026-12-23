"""Tạo CSDL cho các tenant giả lập của V4 (crm_tools.TENANTS). Không bao giờ ghi đè CSDL đã có.

  python3 crm_tenants.py setup            # tạo những CSDL còn thiếu
  python3 crm_tenants.py create hoa-lac /tmp/hl.sqlite3

an-phu: dữ liệu mẫu của demo_business (db_v1.initialize).
hoa-lac: CSDL V1 rỗng rồi nạp tenants/hoa_lac_seed.sql (số liệu khác An Phú, để thử chéo tenant).
"""
import argparse
import sys
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'demo_business'))

SEEDS = {'hoa-lac': ROOT / 'tenants' / 'hoa_lac_seed.sql'}


def create(tenant, dest):
    from db_v1 import connect, initialize
    dest = Path(dest)
    if tenant == 'an-phu':
        return initialize(dest)
    if tenant not in SEEDS:
        raise ValueError(f'Không có dữ liệu mẫu cho tenant {tenant!r}')
    initialize(dest, seed=False)
    try:
        with closing(connect(dest, write=True)) as db:
            db.executescript('BEGIN;\n' + SEEDS[tenant].read_text(encoding='utf-8') + '\nCOMMIT;')
            if db.execute('PRAGMA foreign_key_check').fetchone():
                raise ValueError('Phát hiện tham chiếu lỗi')
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return dest


def setup():
    from crm_tools import TENANTS
    for tenant, db in TENANTS.items():
        if Path(db).exists():
            print(f'Giữ nguyên {tenant}: {db}')
        else:
            Path(db).parent.mkdir(parents=True, exist_ok=True)
            print(f'Đã tạo {tenant}: {create(tenant, db)}')


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('setup')
    c = sub.add_parser('create')
    c.add_argument('tenant')
    c.add_argument('dest', type=Path)
    a = p.parse_args()
    if a.cmd == 'setup':
        setup()
    else:
        print(create(a.tenant, a.dest))


if __name__ == '__main__':
    main()
