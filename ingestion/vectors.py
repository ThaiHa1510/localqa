"""Small, offline LSA example. Fit only on the authorized corpus."""
def similarities(query, texts, dimensions=2):
    import numpy as np
    from processor import tokens
    sets = [tokens(s) for s in texts]
    vocab = sorted(set().union(*sets))
    if not vocab or dimensions < 1:
        raise ValueError("Cần từ vựng và số chiều dương.")
    if len(vocab) * len(sets) > 2_000_000 or len(sets) > 1000:
        raise ValueError("Tập quá lớn cho demo LSA. Tìm lại không kèm --lsa.")
    index = {w: i for i, w in enumerate(vocab)}
    def encode(words):
        x = np.zeros(len(index))
        for w in words:
            if w in index:
                x[index[w]] = 1
        return x

    matrix = np.stack([encode(s) for s in sets])
    idf = np.log((1 + len(sets)) / (1 + matrix.sum(axis=0))) + 1
    matrix *= idf
    _, singular, vt = np.linalg.svd(matrix, full_matrices=False)
    basis = vt[:min(dimensions, int((singular > 1e-10).sum()))].T
    vectors = np.vstack([encode(tokens(query)) * idf, matrix]) @ basis
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    unit = np.divide(vectors, lengths, out=np.zeros_like(vectors), where=lengths > 1e-10)
    return vectors, unit[1:] @ unit[0]


def demo(tokenizer_path=None):
    from processor import tokens
    from research import features
    query = "Cho tôi biết công nợ quá hạn"
    texts = ["Hóa đơn công nợ quá hạn", "Hóa đơn chưa thanh toán",
             "Doanh số theo khu vực", "Báo cáo doanh số tháng"]
    vectors, scores = similarities(query, texts)
    result = dict(question=query, tokens=sorted(tokens(query)), sparse=dict(sorted(features(query).items())),
                embedding=vectors[0].round(4).tolist(),
                results=[dict(text=s, embedding=v.round(4).tolist(), cosine=round(float(c), 4))
                         for s, v, c in zip(texts, vectors[1:], scores)])
    if tokenizer_path:
        from tokenizers import Tokenizer
        tokenizer = Tokenizer.from_file(str(tokenizer_path))
        encoded = tokenizer.encode(query, add_special_tokens=False)
        result["llm"] = dict(ids=encoded.ids, count=len(encoded.ids),
                             offsets=encoded.offsets, decoded=tokenizer.decode(encoded.ids))
    return result
