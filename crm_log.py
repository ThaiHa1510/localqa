"""Nhật ký truy vấn V4 (R13): mỗi câu hỏi qua crm_ask ghi một dòng JSON.

Ghi: thời điểm, id token (12 ký tự đầu của hash, không phải token), tenant, vai trò, câu hỏi,
loại kết quả, lời gọi công cụ, có dùng --semantic hay không. KHÔNG ghi token, KHÔNG ghi số liệu
trả về. Tệp tạo với quyền 0600 và chỉ nối thêm (O_APPEND), mỗi dòng một lần ghi.
"""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LOG = ROOT / 'tenants' / 'crm_queries.jsonl'
KINDS = {'tool', 'clarify', 'rag', 'deny', 'refuse', 'auth_error'}


def record(question, kind, token_id=None, session=None, call=None, semantic=False, path=LOG, now=None):
    """Nối một dòng vào nhật ký. call là {"tool", "args"} hoặc None."""
    if kind not in KINDS:
        raise ValueError(f'Loại kết quả lạ: {kind!r}')
    entry = {
        'ts': (now or datetime.now(timezone.utc)).isoformat(timespec='seconds'),
        'token_id': token_id,
        'tenant': session.tenant if session else None,
        'role': session.role if session else None,
        'question': question,
        'kind': kind,
        'call': {'tool': call['tool'], 'args': call['args']} if call else None,
        'semantic': bool(semantic),
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    os.fchmod(fd, 0o600)            # R14: đặt lại quyền ở mỗi lần ghi, kể cả tệp đã có sẵn
    with os.fdopen(fd, 'a', encoding='utf-8') as f:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    return entry


def read(path=LOG):
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
