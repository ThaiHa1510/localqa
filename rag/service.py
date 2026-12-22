"""Fail closed on stale rights, changed documents, or unsupported model output."""
import re
from audit import audit
from ingestion.normalize import clean
from ingestion.store import authorized
from lora.prompt import REFUSAL
from .encoding import concepts
from .retrieval import retrieve, ID

NOTICE = {
    "insufficient": REFUSAL,
    "changed": "Nguồn hoặc quyền đã thay đổi. Hãy hỏi lại.",
    "conflict": "Nguồn có số liệu hoặc trạng thái khác nhau. Cần đối chiếu thủ công.",
    "invalid_model_output": "Không thể xác minh trích dẫn của model.",
    "model_unavailable": "Model cục bộ không khả dụng. Kiểm tra cấu hình.",
    "use_sql": "Cần báo cáo SQL đã đối soát để tính chỉ số tổng hợp.",
}


def refusal(status, sources=None):
    return dict(status=status, answer=NOTICE[status], sources=sources or [])


def conflict(hits, docs):
    values = set()
    statuses = set()
    for k in hits:
        text = docs[k][2]
        numbers = tuple(re.findall(r"\d+(?:[.,]\d+)?", text))
        if numbers:
            values.add(numbers)
        statuses.update(concepts(text))
    return (len(values) > 1 or {"paid","unpaid"} <= statuses
            or {"not_due","overdue"} <= statuses or {"cancelled","paid"} <= statuses)


def ask(db, tenant, role, query, *, generator=None, mode="hybrid", encoder=None,
        threshold=None, persist=True, explain=False, valid=None):
    if not isinstance(query, str) or not query.strip() or len(query) > 600:
        raise ValueError("Câu hỏi cần từ 1 đến 600 ký tự.")
    query = clean(query)[0]
    if len(set(ID.findall(query.casefold()))) != 1 and re.search(
            r"\b(tổng cộng|tổng số|tổng tiền|tổng doanh thu|bình quân|trung bình|cộng tất cả|bao nhiêu hóa đơn|tổng công nợ)\b",
            query, re.I):
        return refusal("use_sql")
    docs = authorized(db, tenant, role)
    candidates = retrieve(db, tenant, query, docs, mode, encoder, threshold, persist)

    def current():
        return (valid is None or valid()) and docs == authorized(db, tenant, role)

    if not current():
        return refusal("changed")
    if not candidates:
        return refusal("insufficient")
    hits = [c["key"] for c in candidates]
    sources = [(f"{docs[k][0]}:{docs[k][1]}", docs[k][2]) for k in hits[:5]]
    # A status constraint must not hide contradictory versions of the same business record.
    matched_ids = {code for k in hits for code in ID.findall(docs[k][2].casefold())}
    related = [k for k, (_, _, body) in docs.items()
               if matched_ids.intersection(ID.findall(body.casefold()))]
    if conflict(hits, docs) or (related and conflict(related, docs)):
        refs = list(dict.fromkeys(hits + related))[:5]
        return refusal("conflict", [f"{docs[k][0]}:{docs[k][1]}" for k in refs])
    try:
        ids = generator(query, sources) if generator else [1]
    except (ValueError, KeyError, TypeError, IndexError):
        return refusal("invalid_model_output")
    except Exception:
        return refusal("model_unavailable")
    if not isinstance(ids, list) or any(type(i) is not int or not 1 <= i <= len(sources) for i in ids):
        return refusal("invalid_model_output")
    if not ids:
        return refusal("insufficient")
    ids = list(dict.fromkeys(ids))
    latest = authorized(db, tenant, role)
    if docs != latest or (valid is not None and not valid()):
        return refusal("changed")
    answer = audit(ids, hits, docs, latest)
    result = dict(status="answered", answer=answer, sources=[sources[i-1][0] for i in ids])
    if explain:
        result["ranking"] = candidates[:5]
    return result
