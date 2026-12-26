"""Phiên V4 từ token (R11): máy chủ cấp token, chỉ lưu hash kèm tenant, vai trò và hạn dùng.

Token chỉ hiện một lần lúc cấp. Kho lưu SHA-256 của token, nên đọc được kho cũng không dùng
được token. Token không tồn tại, hết hạn, đã thu hồi, hoặc gắn với tenant/vai trò không còn
đăng ký thì không mở được phiên.

  python3 crm_auth.py issue --tenant an-phu --role sales --days 30 > ~/.localqa/sales.crm-token
  python3 crm_auth.py list
  python3 crm_auth.py revoke <id>
"""
import argparse
import hashlib
import json
import os
import secrets
from datetime import date, timedelta
from pathlib import Path

from crm_tools import ROLES, TENANTS, Session

ROOT = Path(__file__).resolve().parent
STORE = ROOT / 'tenants' / '.crm_tokens.json'


class AuthError(Exception):
    """Không mở được phiên. Không câu hỏi nào được xử lý."""


def _hash(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def _load(store):
    store = Path(store)
    return json.loads(store.read_text(encoding='utf-8')) if store.exists() else {}


def _save(store, data):
    store = Path(store)
    store.parent.mkdir(parents=True, exist_ok=True)
    tmp = store.with_suffix('.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, store)


def issue(tenant, role, days=30, store=STORE, today=None):
    """Cấp token mới. Trả token (chỉ lần này). Kho chỉ giữ hash."""
    if tenant not in TENANTS:
        raise AuthError(f'Tenant chưa đăng ký: {tenant!r}')
    if role not in ROLES:
        raise AuthError(f'Vai trò không hợp lệ: {role!r}')
    if not 1 <= int(days) <= 365:
        raise AuthError('Hạn dùng phải từ 1 đến 365 ngày.')
    token = secrets.token_urlsafe(32)
    data = _load(store)
    issued = today or date.today()
    # R14: hạn N ngày gồm cả ngày cấp, nên ngày dùng cuối là ngày cấp + N - 1.
    expires = (issued + timedelta(days=int(days) - 1)).isoformat()
    data[_hash(token)] = dict(tenant=tenant, role=role, issued=issued.isoformat(), expires=expires)
    _save(store, data)
    return token


def session(token, store=STORE, today=None):
    """Token -> Session. Mọi lỗi đều là AuthError, không tiết lộ token nào tồn tại."""
    if not isinstance(token, str) or not token.strip():
        raise AuthError('Thiếu token.')
    entry = _load(store).get(_hash(token.strip()))
    if not entry:
        raise AuthError('Token không hợp lệ hoặc đã thu hồi.')
    now = (today or date.today()).isoformat()
    if now > entry['expires']:
        raise AuthError('Token đã hết hạn.')
    if now < entry.get('issued', now):
        raise AuthError('Token chưa tới ngày dùng.')
    if entry['tenant'] not in TENANTS or entry['role'] not in ROLES:
        raise AuthError('Token gắn với tenant hoặc vai trò không còn đăng ký.')
    return Session(entry['tenant'], entry['role'])


def token_id(token):
    """id dùng trong list/revoke và nhật ký: 12 ký tự đầu của hash, không phải token."""
    return _hash(token.strip())[:12] if isinstance(token, str) and token.strip() else None


def listing(store=STORE):
    """(id, tenant, role, expires). id là 12 ký tự đầu của hash, không phải token."""
    return [(h[:12], e['tenant'], e['role'], e['expires']) for h, e in sorted(_load(store).items())]


def revoke(token_id, store=STORE):
    data = _load(store)
    hits = [h for h in data if h.startswith(token_id)] if len(token_id) >= 8 else []
    if len(hits) != 1:
        return False
    del data[hits[0]]
    _save(store, data)
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0], allow_abbrev=False)
    p.add_argument('--store', type=Path, default=STORE)
    sub = p.add_subparsers(dest='cmd', required=True)
    i = sub.add_parser('issue')
    i.add_argument('--tenant', required=True, choices=sorted(TENANTS))
    i.add_argument('--role', required=True, choices=sorted(ROLES))
    i.add_argument('--days', type=int, default=30)
    sub.add_parser('list')
    r = sub.add_parser('revoke')
    r.add_argument('id')
    a = p.parse_args()
    if a.cmd == 'issue':
        print(issue(a.tenant, a.role, a.days, a.store))
    elif a.cmd == 'list':
        for row in listing(a.store):
            print('  '.join(row))
    else:
        raise SystemExit(0 if revoke(a.id, a.store) else 'Không tìm thấy đúng một token có id đó.')


if __name__ == '__main__':
    main()
