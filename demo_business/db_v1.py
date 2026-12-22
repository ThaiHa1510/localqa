"""Separate demo initialization, migration and period protection."""
import argparse
from contextlib import closing
from pathlib import Path
import sqlite3
from datetime import date

ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT / 'company_v1.sqlite3'
TABLES = dict(customers='created_at', leads='created_at', loss_dates='lost_at',
              invoices='issue_date', payments='paid_at', refunds='refunded_at',
              credit_notes='credited_at')


def iso(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError(f'Ngày ISO không hợp lệ: {value}')
    return value


def connect(path, write=False):
    uri = Path(path).resolve().as_uri() + ('?mode=rw' if write else '?mode=ro')
    db = sqlite3.connect(uri, uri=True)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    if db.execute('PRAGMA user_version').fetchone()[0] != 1:
        db.close()
        raise ValueError('Cần CSDL V1. Chạy python3 db_v1.py --from-db <db cũ> để tạo bản sao.')
    return db


def guards():
    # No caller-supplied identifiers. Updating an old lead would rewrite its history.
    for table, col in TABLES.items():
        for op, refs in (('INSERT',['NEW']), ('UPDATE',['OLD','NEW']), ('DELETE',['OLD'])):
            expr = ' OR '.join(f'{r}.{col} <= (SELECT MAX(through_date) FROM closed_periods)' for r in refs)
            yield f"""CREATE TRIGGER lock_{table}_{op} BEFORE {op} ON {table}
            WHEN {expr} BEGIN SELECT RAISE(ABORT,'Period locked'); END;"""


def initialize(dest=DEFAULT, source=None, seed=True):
    dest = Path(dest)
    # Exclusive creation never overwrites a populated database.
    dest.touch(exist_ok=False)
    try:
        with closing(sqlite3.connect(dest)) as db:
            if source:
                with closing(sqlite3.connect(Path(source).resolve().as_uri()+'?mode=ro',uri=True)) as old:
                    old.backup(db)
                if db.execute('PRAGMA user_version').fetchone()[0] != 0:
                    raise ValueError('Chỉ hỗ trợ nâng cấp bản LocalQA v0.')
            else:
                for name in (['schema','seed'] if seed else ['schema']):
                    db.executescript((ROOT/f'sql/{name}.sql').read_text(encoding='utf-8'))
            db.executescript('PRAGMA foreign_keys=ON; BEGIN;\n'+
                             (ROOT/'sql/v1.sql').read_text(encoding='utf-8')+
                             '\n'.join(guards())+'\nCOMMIT;')
            if db.execute('PRAGMA foreign_key_check').fetchone():
                raise ValueError('Phát hiện tham chiếu lỗi')
            if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('SQLite integrity check failed')
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    return dest


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--from-db',type=Path)
    p.add_argument('--dest',type=Path,default=DEFAULT)
    args = p.parse_args()
    print(initialize(args.dest,args.from_db))
