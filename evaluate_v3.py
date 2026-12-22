"""Small offline retrieval benchmark. Never loads a company DB or calls an LLM by default."""
import argparse
import json
from pathlib import Path
from statistics import mean

from ingestion.normalize import clean
from ingestion.store import database, ingest, authorized
from rag.encoding import E5
from rag.generation import ollama
from rag.retrieval import retrieve
from rag.service import ask

ROOT = Path(__file__).resolve().parent


def fixtures(db):
    for folder, file, name in [("processor", "cong-no.csv", "hd"), ("rag", "quy-dinh.md", "policy")]:
        ingest(db, ROOT/"examples"/folder/file, "sen", name, ["finance"])


def evaluate(db, mode, encoder=None, threshold=None):
    docs = authorized(db, "sen", "finance")
    cases = json.loads((ROOT / "examples/rag/eval.json").read_text())
    recall, rr, negatives, errors = [], [], [], []
    for q, expected in cases:
        ranking = retrieve(db, "sen", clean(q)[0], docs, mode, encoder, threshold)
        keys = [row["key"] for row in ranking]
        if expected is None:
            negatives.append(not keys)
            if keys:
                errors.append(q)
        else:
            if expected not in docs:
                raise ValueError("Nhãn không khớp dữ liệu mẫu.")
            recall.append(expected in keys[:5])
            rr.append(1/(1+keys.index(expected)) if expected in keys else 0)
            if keys[:1] != [expected]:
                errors.append(q)
    return dict(mode=mode, found_at_5=sum(recall), positive=len(rr), recall_at_5=round(mean(recall),4),
                mrr=round(mean(rr),4), rejected=sum(negatives), negative=len(negatives), check=errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--e5")
    parser.add_argument("--threshold", type=float)
    parser.add_argument("--ollama")
    args = parser.parse_args()
    with database(":memory:") as db:
        fixtures(db)
        enc = E5(args.e5) if args.e5 else None
        for mode in ("keyword","semantic","hybrid"):
            print(json.dumps(evaluate(db, mode, enc, args.threshold), ensure_ascii=False))
        if args.ollama:
            model = ollama(args.ollama)
            for q in ("Khách trả chậm", "Tổng tiền hóa đơn HD-101 là bao nhiêu?",
                      "Hóa đơn nào đã trả tiền", "Thuế của HD-101", "HD-999"):
                res = ask(db,"sen","finance",q, generator=model, encoder=enc, threshold=args.threshold)
                print(q, res["status"], res["sources"])
