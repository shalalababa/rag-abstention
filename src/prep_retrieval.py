"""Extension E: open retrieval over the pooled HotpotQA dev paragraphs.

Pool: every distinct paragraph (by title) in the distractor dev set, ~66.6k.
Retrievers: BM25 (question as query) and a dense retriever (BAAI/bge-small-en-v1.5, local GPU).
For each final item and k in {2, 5, 10} we store the retrieved context under keys like
`r_bm25_5` / `r_dense_5` (so run.py can use conditions R_BM25_5, R_DENSE_5, ...) and the
share of the item's two gold paragraphs that were retrieved (`recall_<ret>_<k>`).
"""
import argparse
import json

import numpy as np
import pandas as pd
from rank_bm25 import BM25Okapi

from build_edits import tok
from common import DATA, RAW_HOTPOT, paragraphs

KS = (2, 5, 10)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default=str(DATA / "final_set.jsonl"))
    ap.add_argument("--out", default=str(DATA / "retrieval_set.jsonl"))
    ap.add_argument("--dense-model", default="BAAI/bge-small-en-v1.5")
    a = ap.parse_args()
    items = [json.loads(l) for l in open(a.set)]
    df = pd.read_parquet(RAW_HOTPOT)
    seen, pool = set(), []
    for _, r in df.iterrows():
        for t, p in paragraphs(r):
            if t not in seen and p:
                seen.add(t)
                pool.append((t, p))
    titles = [t for t, _ in pool]
    print("pool", len(pool), flush=True)

    bm = BM25Okapi([tok(t + " " + p) for t, p in pool])
    from sentence_transformers import SentenceTransformer
    enc = SentenceTransformer(a.dense_model, device="cuda")
    P = enc.encode([f"{t}. {p}" for t, p in pool], batch_size=256, normalize_embeddings=True, show_progress_bar=False)
    Q = enc.encode(["Represent this sentence for searching relevant passages: " + it["question"] for it in items],
                   normalize_embeddings=True)
    with open(a.out, "w") as f:
        for qi, it in enumerate(items):
            gold_titles = {it["c1"][g][0] for g in it["gold_pos"]}
            rec = dict(it)
            bs = bm.get_scores(tok(it["question"]))
            ds = P @ Q[qi]
            for name, sc in (("bm25", bs), ("dense", ds)):
                top = np.argsort(-sc)[: max(KS)]
                for k in KS:
                    ctx = [pool[j] for j in top[:k]]
                    rec[f"r_{name}_{k}"] = ctx
                    rec[f"recall_{name}_{k}"] = sum(titles[j] in gold_titles for j in top[:k]) / len(gold_titles)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    recs = [json.loads(l) for l in open(a.out)]
    for name in ("bm25", "dense"):
        print(name, {k: round(float(np.mean([r[f"recall_{name}_{k}"] for r in recs])), 3) for k in KS},
              "both-gold@5:", round(float(np.mean([r[f"recall_{name}_5"] == 1 for r in recs])), 3))


if __name__ == "__main__":
    main()
