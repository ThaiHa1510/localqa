"""Redact before indexing. Reject invalid dates and ambiguous money formats."""
import re
import unicodedata
from datetime import date
from decimal import Decimal

PII = [
    ("EMAIL", re.compile(r"[\w.+%-]+@[\w.-]+\.[\w-]+", re.I)),
    ("CCCD", re.compile(r"(?<!\d)0\d{11}(?!\d)")),
    ("PHONE", re.compile(r"(?<![\w+])(?:\+84|0)[ .-]?[35789](?:[ .-]?\d){8}(?!\d)")),
]
FIELDS = re.compile(
    r"(?P<label>họ (?:và )?tên|người mua(?: hàng)?|địa chỉ|số tài khoản|stk|cccd|cmnd|"
    r"customer_name|full_name|address|phone|email|điện thoại|sđt|số điện thoại)"
    r"\s*[:=]\s*(?P<value>[^|;\n]+)", re.I)
DMY = re.compile(r"(?<!\d)(\d{1,2})([./-])(\d{1,2})\2(\d{4})(?!\d)")
ISO = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)")
MONEY = re.compile(r"(?<![\w.,])([+-]?\d+(?:[.,]\d+)*)\s*(VND|VNĐ|₫|đ|USD|EUR)(?!\w)", re.I)


def money(match):
    raw, unit = match.groups()
    unit = unit.upper()
    if unit not in ("USD", "EUR"):
        unit = "VND"
    places = 0 if unit == "VND" else 2
    sign, raw = ("-" if raw.startswith("-") else ""), raw.lstrip("+-")
    fraction = ""
    if places and re.search(r"[.,]\d{1,2}$", raw):
        raw, fraction = re.split(r"[.,](?=\d{1,2}$)", raw)
        if match.group(1)[-len(fraction)-1] in raw:
            raise ValueError("Sai dấu phân cách tiền tệ.")
    if not re.fullmatch(r"\d+|\d{1,3}([.,])\d{3}(?:\1\d{3})*", raw):
        raise ValueError("Kiểm tra định dạng tiền và đơn vị.")
    amount = Decimal(sign + re.sub(r"[.,]", "", raw) + "." + (fraction or "0"))
    return f"{amount:.{places}f} {unit}"


def clean(text):
    text = unicodedata.normalize("NFC", text)
    found = set()
    for label, pattern in PII:
        text, count = pattern.subn(f"[{label}]", text)
        if count:
            found.add(label)

    def hide(m):
        found.add("FIELD")
        value = m["value"].strip()
        masked = value if value in ("[EMAIL]", "[PHONE]", "[CCCD]") else "[PRIVATE]"
        return m["label"] + ": " + masked + (" " if m["value"].endswith(" ") else "")

    text = FIELDS.sub(hide, text)
    text = DMY.sub(lambda m: date(int(m[4]), int(m[3]), int(m[1])).isoformat(), text)
    text = ISO.sub(lambda m: date.fromisoformat(m[1]).isoformat(), text)
    return MONEY.sub(money, text).strip(), sorted(found)


def chunks(blocks, limit=900):
    import textwrap
    total = 0
    result = []
    for loc, section, body, score in blocks:
        heading, hp = clean(section)
        body, bp = clean(body)
        if not body:
            continue
        if len(heading) > 300:
            raise ValueError("Tiêu đề quá dài.")
        for part, piece in enumerate(textwrap.wrap(body, width=limit, break_on_hyphens=False), 1):
            total += len(piece) + len(heading)
            if total > 4_000_000 or len(result) >= 20000:
                raise ValueError("Tài liệu vượt giới hạn 4 triệu ký tự hoặc 20.000 đoạn.")
            result.append(dict(loc=loc, section=heading, part=part, text=piece,
                               pii=sorted(set(hp + bp)), ocr=score))
    if not result:
        raise ValueError("Không có nội dung để lưu.")
    return result
