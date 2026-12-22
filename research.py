from processor import tokens
from math import log, sqrt

def features(s):
    t = tokens(s)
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

def idf_table(docs):
    """Inverse document frequency: rare words weigh more than words found everywhere."""
    df = {}
    for _,_,s in docs.values():
        for w in tokens(s):
            df[w] = df.get(w,0)+1
    n = len(docs)
    return lambda w: log((n+1)/(df.get(w,0)+1))+1

# Minimum IDF-weighted share of the question a passage must explain, through its own
# words or learned synonyms. Unknown words (e.g. "giá" when no source mentions price)
# have the highest IDF, so off-topic questions fall below this gate.
MIN_EXPLAINED = 0.75
# Keep passages scoring at least this fraction of the best hit, so weak matches in a
# larger corpus do not flood the number-conflict audit...
RELATIVE_CUTOFF = 0.75

def rank(q,docs,weights):
    x = features(q)
    if not x:
        return []
    idf = idf_table(docs)
    total = sum(idf(w) for w in x)
    # A number in the question is a constraint ("ở 2000 °C", "bản 2.0"): a passage that
    # does not contain it answers a different question, however well the words match.
    numbers = {w for w in x if w.isdigit()}
    hits = []
    for k,(_,_,s) in docs.items():
        words = tokens(s)
        if not numbers <= words:
            continue
        shared = set(x)&words
        w = weights.get(k,{})
        learned = score(x,w)
        coverage = sum(idf(t) for t in shared)/total
        explained = sum(idf(t) for t in x if t in words or w.get(t,0)>0)/total
        if explained < MIN_EXPLAINED:
            continue
        if (len(shared)>=2 and coverage>=0.6) or (learned>=0.85 and shared):
            hits.append((coverage+learned,coverage,k))
    hits.sort(reverse=True)
    if not hits:
        return []
    best = hits[0][0]
    best_cov = max(c for _,c,_ in hits)
    # ...but keep any passage the keywords alone match about as well as the best one,
    # so training can never hide a source that contradicts the top answer.
    return [k for s,c,k in hits if s >= best*RELATIVE_CUTOFF or c >= best_cov*RELATIVE_CUTOFF]
