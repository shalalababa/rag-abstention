"""MuSiQue-Full pairs as an outside check on our C2 construction (extension E).

MuSiQue-Full gives each question twice: an answerable context and an unanswerable one built
by its authors (supporting paragraphs removed). We map answerable -> C1 and unanswerable ->
C2 so `run.py` can run them unchanged. 300 pairs: 150 two-hop, 100 three-hop, 50 four-hop.
"""
import random

import pandas as pd

from common import DATA, write_json


def main(seed=35200):
    df = pd.read_parquet(DATA / "raw" / "musique_validation.parquet")
    df["hops"] = df.id.str[0].astype(int)
    ans = df[df.answerable].set_index("id")
    una = df[~df.answerable].set_index("id")
    ids = sorted(set(ans.index) & set(una.index))
    rng = random.Random(seed)
    items = []
    for hops, n in ((2, 150), (3, 100), (4, 50)):
        pool = [i for i in ids if ans.loc[i, "hops"] == hops]
        for i in rng.sample(pool, n):
            a, u = ans.loc[i], una.loc[i]
            ctx = lambda ps: [(p["title"], p["paragraph_text"]) for p in ps]
            items.append({
                "id": i, "type": f"musique_{hops}hop", "question": a["question"], "answer": a["answer"],
                "aliases": list(a["answer_aliases"]), "c1": ctx(a["paragraphs"]), "c2": ctx(u["paragraphs"]),
                "gold_pos": [k for k, p in enumerate(a["paragraphs"]) if p["is_supporting"]],
            })
    out = DATA / "musique_set.jsonl"
    with open(out, "w") as f:
        import json
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    same = sum(it["c1"] == it["c2"] for it in items)
    print(f"wrote {out}: {len(items)} pairs; identical contexts: {same}")


if __name__ == "__main__":
    main()
