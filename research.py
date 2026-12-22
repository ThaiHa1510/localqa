import re, unicodedata
from processor import tokens
from math import log, sqrt

# processor.STOP drops "không" because most questions end with it as a yes/no particle
# ("Sen có SSO không"). Inside a sentence it negates ("lead không ở trạng thái won"),
# and dropping it there made "Tỷ lệ thắng khi không có lead" match a different line.
# processor.tokens is shared with ingestion/ and lora/, so the fix lives here.
NEGATION = 'không'
TRAILING = {'không', 'ạ', 'à', 'nhỉ', 'nhé', 'vậy', 'chứ', 'hả', 'phải'}
# A number after a period word is a parameter of the question ("tháng 11"), not a fact
# a definition must contain, so it is left out of matching and of the number gate.
PERIOD = re.compile(r'\b(tháng|quý|năm|kỳ)\s+(\d{1,4})\b')
# ...but asking for the value of a period is a report query: official figures come
# from SQL reports (report_policy.md), never from a RAG passage.
VALUE = re.compile(r'\b(bao nhiêu|mấy|số lượng|tổng cộng)\b')
# Exception: the passage itself states a value that holds for every period
# ("99,9% mỗi tháng"), so it does answer "uptime cam kết tháng 12 là bao nhiêu".
RECURRING = re.compile(r'\b(mỗi|hằng|hàng)\s+(tháng|quý|năm|kỳ)\b', re.I)

# Compounds where "không" is not a negation ("không gian làm việc" = workspace).
NOT_NEGATION = re.compile(r'\bkhông\s+(gian|khí|quân|phận|lưu|dây)\b')

def _words(s):
    return re.findall(r'\w+', unicodedata.normalize('NFC', s.lower()))

def _negated(words):
    return NEGATION in _words(NOT_NEGATION.sub('', ' '.join(words)))

def terms(s):
    """Passage terms: processor.tokens plus the negation word wherever it appears."""
    t = tokens(s)
    return t | {NEGATION} if _negated(_words(s)) else t

def question_terms(s):
    """Question terms: negation kept only before the trailing particles, period numbers removed."""
    words = _words(PERIOD.sub(r'\1', s))
    while words and words[-1] in TRAILING:
        words.pop()
    t = tokens(' '.join(words))
    return t | {NEGATION} if _negated(words) else t

def asks_period_value(q):
    q = unicodedata.normalize('NFC', q.lower())
    return bool(PERIOD.search(q) and VALUE.search(q))

def features(s):
    t = question_terms(s)
    # Sorted so that fit() writes the same weights file on every run (set order varies
    # with PYTHONHASHSEED, which changes key order and float summation order).
    return {w:1/sqrt(len(t)) for w in sorted(t)}

def score(x,w):
    return sum(v*w.get(k,0) for k,v in x.items())

def fit(docs, rows, epochs=12):
    # Multiclass perceptron with one output per passage.
    weights = {k:{} for k in docs}
    examples = []
    for r in rows:
        ids = [k for k,(p,_,s) in docs.items() if p==r['source'] and r['quote'].strip() and r['quote'] in s]
        x = features(r['question'])
        if len(ids)!=1 or not x:
            raise ValueError(f'Mẫu thiếu từ khóa hoặc nguồn không duy nhất: {r}')
        examples.append((x,ids[0]))
    for _ in range(epochs):
        for x,y in examples:
            rival = max((k for k in docs if k!=y),key=lambda k:score(x,weights[k]),default=None)
            if not rival or score(x,weights[y])-score(x,weights[rival])<1:
                for word,v in x.items():
                    weights[y][word]=weights[y].get(word,0)+v
                    if rival:
                        weights[rival][word]=weights[rival].get(word,0)-v
    return weights

def doc_freq(docs):
    df = {}
    for _,_,s in docs.values():
        for w in terms(s):
            df[w] = df.get(w,0)+1
    return df

def idf_table(docs):
    """Inverse document frequency: rare words weigh more than words found everywhere."""
    df = doc_freq(docs)
    n = len(docs)
    return lambda w: log((n+1)/(df.get(w,0)+1))+1

# Minimum IDF-weighted share of the question a passage must explain, through its own
# words or learned synonyms. Unknown words (e.g. "giá" when no source mentions price)
# have the highest IDF, so off-topic questions fall below this gate.
MIN_EXPLAINED = 0.75
# Keep passages scoring at least this fraction of the best hit, so weak matches in a
# larger corpus do not flood the number-conflict audit...
RELATIVE_CUTOFF = 0.75

# Two sources that contradict each other state the same fact, so their own texts are
# alike ("giới hạn dung lượng tệp tải lên ... MB mỗi tệp"). A passage with numbers whose
# text overlaps the top hit by at least this IDF share (on topic words, see COMMON_SHARE)
# goes to the number-conflict audit even if it failed the ranking gates. Measured on the
# demo corpus: the real 50/100 MB pair is 0.49, unrelated pairs at most 0.31.
RELATED_OVERLAP = 0.4
# Words found in more than this share of passages ("sen", or "dữ liệu" from the
# "Dữ liệu giả lập." prefix on every line) say nothing about the topic.
COMMON_SHARE = 0.3
# Learned score from which train.json alone can make a passage a candidate.
LEARNED_MATCH = 0.85
# Coverage from which the winner counts as matching the whole question on its own words.
FULL_COVERAGE = 0.9
# Built-in scope group: a question about one period is not answered by a line about
# another ("ngày" is left out: "ngày nào" asks for a date and appears everywhere).
PERIODS = ['tuần', 'tháng', 'quý', 'năm']
NAME_WORD = re.compile(r'[^\W\d_][\w/-]*')
SENTENCE_START = '.!?:“"('
# External sources carry their citation at the start of the line (docs/du-lieu.md):
# "Nguồn NASA NTRS, 1984, “Tiêu đề”, https://... . Nội dung." The citation's words,
# years and URL digits are shared by every line from that report, so the conflict
# pull looks only at the claim after it.
CITATION = re.compile(r'^\s*(dữ liệu giả lập\.\s*)?nguồn\b.*?https?://\S+\s*', re.I)

def claim(s):
    return CITATION.sub('', s)

def names(docs):
    """Terms written with a capital letter mid-sentence somewhere in the corpus: plan,
    material and product names ("gói Cơ bản", "Pyrochlore", "YSZ"). A verb like "tính" is
    never capitalised mid-sentence, however rare it is in a small corpus."""
    out = set()
    for _,_,s in docs.values():
        for m in NAME_WORD.finditer(s):
            before = s[:m.start()].rstrip()
            if m.group()[0].isupper() and before and before[-1] not in SENTENCE_START:
                out |= {t for t in terms(m.group()) if len(t) > 1}
    return out

def off_object(q, key, docs, weights):
    """Names the question asks about that the corpus knows but this passage does not
    mention, and that training did not tie to it. "Lớp phủ pyrochlore … bao nhiêu W/m·K"
    must not be answered with the PS/HYSZ line: the corpus knows pyrochlore, the line
    does not mention it, so the line answers a question about a different object."""
    words, learned, df = terms(docs[key][2]), weights.get(key, {}), doc_freq(docs)
    rare = max(3, COMMON_SHARE*len(docs))
    known = names(docs)
    return sorted(t for t in features(q) if t not in words and t in known
                  and learned.get(t, 0) <= 0 and df.get(t, 0) <= rare)

def _norm(text):
    return ' '.join(unicodedata.normalize('NFC', text).casefold().split())

def _mentions(text, phrase):
    return re.search(r'(?<!\w)' + re.escape(phrase) + r'(?!\w)', text) is not None

def load_scopes(folder):
    """PERIODS plus the reviewed groups in <folder>/scopes.json, if the corpus has one."""
    import json
    from pathlib import Path
    path = Path(folder) / 'scopes.json'
    extra = json.loads(path.read_text(encoding='utf-8'))['groups'] if path.is_file() else []
    return [PERIODS] + [[_norm(p) for p in g] for g in extra]

def scope_conflict(q, text, scopes=None):
    """A group the question and the passage both use, with different values: the question
    names A, the passage names B, the passage never mentions A and the question never
    mentions B (one condition: the two sets do not meet). "Tỷ lệ thắng cohort theo quý…" must not be answered by "…chốt cuối tháng",
    nor "Import CSV khách hàng…" by "Import CSV lead…". A question naming both ("refund
    cho khách … hóa đơn") is not a conflict."""
    qn, tn = _norm(q), _norm(text)
    for group in (scopes if scopes is not None else [PERIODS]):
        asked = {p for p in group if _mentions(qn, p)}
        stated = {p for p in group if _mentions(tn, p)}
        if asked and stated and not asked & stated:
            return sorted(asked) + ['≠'] + sorted(stated)
    return None

def object_refused(q, docs, weights, scopes=None):
    """True when rank refuses only because of the off-object or scope gate. A fallback
    (semantic.py) must not answer such a question: the refusal has a positive reason."""
    hits = rank(q, docs, weights, object_gate=False)
    return bool(hits) and bool(off_object(q, hits[0], docs, weights)
                               or scope_conflict(q, docs[hits[0]][2], scopes))

def rank(q,docs,weights,object_gate=True,scopes=None):
    x = features(q)
    if not x:
        return []
    idf = idf_table(docs)
    total = sum(idf(w) for w in x)
    # A number in the question is a constraint ("ở 2000 °C", "bản 2.0"): a passage that
    # does not contain it answers a different question, however well the words match.
    # Negation is a constraint in the same way: an affirmative line cannot answer
    # "khi không có lead".
    numbers = {w for w in x if w.isdigit() or w == NEGATION}
    hits, rejected, eligible = [], 0, {}
    for k,(_,_,s) in docs.items():
        words = terms(s)
        if not numbers <= words:
            continue
        eligible[k] = words
        shared = set(x)&words
        w = weights.get(k,{})
        learned = score(x,w)
        coverage = sum(idf(t) for t in shared)/total
        explained = sum(idf(t) for t in x if t in words or w.get(t,0)>0)/total
        if explained >= MIN_EXPLAINED and ((len(shared)>=2 and coverage>=0.6) or (learned>=LEARNED_MATCH and shared)):
            hits.append((coverage+learned,coverage,k,learned))
        elif shared and learned >= LEARNED_MATCH:
            rejected = max(rejected, coverage+learned)
    hits.sort(reverse=True)
    if not hits or (asks_period_value(q) and not RECURRING.search(docs[hits[0][2]][2])):
        return []
    best = hits[0][0]
    # Training points this question, more strongly than at the winner, to a passage that
    # failed a gate, while the winner matched on keywords alone: the two signals disagree
    # about the topic, and quoting the keyword match would be a confident wrong answer.
    # A winner whose own words cover the whole question is not a partial keyword match:
    # "Lead qualified nghĩa là gì" must not lose to the line trained on "Lead new nghĩa là gì".
    if rejected > best and hits[0][3] < LEARNED_MATCH and hits[0][1] < FULL_COVERAGE:
        return []
    best_cov = max(c for _,c,_,_ in hits)
    # ...but keep any passage the keywords alone match about as well as the best one,
    # so training can never hide a source that contradicts the top answer.
    keep = [k for s,c,k,_ in hits if s >= best*RELATIVE_CUTOFF or c >= best_cov*RELATIVE_CUTOFF]
    if object_gate and (off_object(q, keep[0], docs, weights)
                        or scope_conflict(q, docs[keep[0]][2], scopes)):
        return []
    return related(x, keep, docs, eligible)


def related(x, keep, docs, eligible=None):
    """Add to keep the passages that state a number about the same thing as keep[0], so
    the audit can see a source that contradicts the top answer. eligible maps passage key
    to its terms, already filtered by the number gate; default: every passage."""
    keep = list(keep)
    if eligible is None:
        eligible = {k: terms(s) for k, (_, _, s) in docs.items()}
    if not any(c.isdigit() for c in claim(docs[keep[0]][2])):
        return keep    # a top answer without numbers cannot be contradicted by one
    idf = idf_table(docs)
    df = doc_freq(docs)
    # At least 3 passages, so the two sides of one conflict never count as "common".
    topical = lambda t: df.get(t,0) <= max(3, COMMON_SHARE*len(docs))
    top = {t for t in terms(claim(docs[keep[0]][2])) if topical(t)}
    top_mass = sum(idf(t) for t in top)
    for k,words in eligible.items():
        text = claim(docs[k][2])
        if k in keep or not any(c.isdigit() for c in text) or len(set(x) & words & top) < 2:
            continue
        own = {t for t in terms(text) if topical(t)}
        shared = sum(idf(t) for t in top & own)
        if shared >= RELATED_OVERLAP*min(top_mass, sum(idf(t) for t in own)):
            keep.append(k)
    return keep
