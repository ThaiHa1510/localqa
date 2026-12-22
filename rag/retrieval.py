"""Independent lexical and vector candidate sets with deterministic RRF."""
import re
from collections import Counter
from math import log
from .encoding import CRM, PATTERN, concepts, norm, unit, vectors

ID = re.compile(r"(?<!\w)[a-zđ]{2,12}[-_]\d[\w-]*(?!\w)", re.I)
STATUS = {"overdue", "not_due", "unpaid", "paid", "cancelled"}
# Keep polarity and dates. Require explicit support for financial subjects.
TOPICS = {"revenue", "profit", "tax", "refund", "salary", "discount", "warranty", "shipping",
          "net_cash", "win_rate", "stock", "lead", "debt"}
FILLER = set("là gì cho tôi biết nào có của thì trong bao nhiêu hãy và ở về với sao những khách".split())


def words(text):
    return set(re.findall(r"\w+", norm(text))) - FILLER


def eligible(query, text):
    q, t = norm(query), norm(text)
    if not set(ID.findall(q)) <= set(ID.findall(t)):
        return False
    if not set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", q)) <= set(re.findall(r"\b\d{4}-\d{2}-\d{2}\b", t)):
        return False
    if not set(re.findall(r"\d+(?:[.,]\d+)?", q)) <= set(re.findall(r"\d+(?:[.,]\d+)?", t)):
        return False
    cq, ct = concepts(q), concepts(t)
    if (cq & STATUS) - ct or (cq & TOPICS) - ct:
        return False
    if "invoice" in cq and "invoice" not in ct and not ID.search(t):
        return False
    if re.search(r"\b(email|họ tên|địa chỉ|số điện thoại|sđt|cccd|stk|tài khoản ngân hàng)\b", q):
        return False
    if "mã hóa đơn:" in t and "|" in t:
        # Reject requests for attributes a structured invoice cannot substantiate.
        extra = words(PATTERN.sub(" ", q)) - words(t)
        if extra - {"tìm","xem","tra","cứu","liệt","kê","hàng","các","đang","thông","tin",
                    "hiện","tại","vui","lòng","về","bị","chi","tiết","tình","trạng","xác","nhận"}:
            return False
    if re.search(r"\b(không|chưa)\b", q) and not (cq & STATUS) and not re.search(r"\b(không|chưa)\b", t):
        return False
    return True


def lexical(query, docs):
    q = words(query)
    if not q:
        return {}
    terms = {k: words(v[2]) for k, v in docs.items()}
    df = Counter(w for row in terms.values() for w in row if w in q)
    weights = {w: 1 + log((1 + len(docs)) / (1 + df[w])) for w in sorted(q)}
    ids = ID.findall(norm(query))
    scores = {}
    for key, bag in terms.items():
        common = q & bag
        coverage = sum(weights[w] for w in sorted(common)) / sum(weights.values())
        if (len(common) >= 2 and coverage >= 0.70) or (ids and coverage >= 0.40):
            scores[key] = coverage
    return scores


def rrf(*rankings, k=60):
    sums = Counter()
    for ranking in rankings:
        for pos, item in enumerate(dict.fromkeys(ranking), 1):
            sums[item] += 1 / (k + pos)
    return sorted(sums, key=lambda item: (-sums[item], item)), sums


def retrieve(db, tenant, query, docs, mode="hybrid", encoder=None, threshold=None, persist=True):
    if mode not in ("keyword", "semantic", "hybrid"):
        raise ValueError("Sai chế độ tìm kiếm.")
    if not docs or not query:
        return []
    filtered = {k: v for k, v in docs.items() if eligible(query, v[2])}
    if not filtered:
        return []
    lex = lexical(query, filtered) if mode != "semantic" else {}
    dense = {}
    if mode != "keyword":
        encoder = encoder or CRM()
        cutoff = encoder.threshold if threshold is None else threshold
        if not 0 < cutoff <= 1:
            raise ValueError("Ngưỡng cosine cần nằm trong (0,1].")
        matrix, _ = vectors(db, tenant, filtered, encoder, persist)
        q = unit(encoder, [query], query=True)[0]
        for key, score in zip(filtered, matrix @ q):
            if score >= cutoff:
                dense[key] = min(1.0, float(score))
    def ordered(scores):
        return sorted(scores, key=lambda k: (-scores[k], k))
    ranked, fused = rrf(ordered(lex), ordered(dense))
    return [dict(key=key, lexical=round(lex.get(key, 0), 5), cosine=round(dense.get(key, 0), 5),
                 rrf=round(fused[key], 7)) for key in ranked]
