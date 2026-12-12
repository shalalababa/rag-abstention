"""Training candidates for the LoRA extension (F): HotpotQA dev questions disjoint from every
pilot/main/backup candidate, same filters as select_items.py, new shuffle (seed 35201).
400 bridge + 200 comparison. They go through build_edits.py and check_c2.py like the main set
but get no human review; training data only. Writes data/candidates_train.json.
"""
import json
import random

import pandas as pd

from common import DATA, RAW_HOTPOT, write_json
from select_items import classify


def main():
    used = set()
    for s in ("pilot", "main", "main2"):
        used |= {c["id"] for c in json.load(open(DATA / f"candidates_{s}.json"))}
    df = pd.read_parquet(RAW_HOTPOT)
    order = list(range(len(df)))
    random.Random(35201).shuffle(order)
    want = {"bridge": 400, "comparison": 200}
    out = {"bridge": [], "comparison": []}
    for i in order:
        row = df.iloc[i]
        if row["id"] in used or len(out[row["type"]]) >= want[row["type"]]:
            continue
        c = classify(row)
        if c["ok"]:
            out[row["type"]].append({"id": row["id"], "row": int(i), "type": row["type"], "question": row["question"],
                                     "answer": row["answer"], "target": c["target"], "gold_idx": c["gold_idx"],
                                     "comp_kind": c.get("comp_kind")})
        if all(len(out[k]) >= want[k] for k in want):
            break
    write_json(DATA / "candidates_train.json", out["bridge"] + out["comparison"])
    print({k: len(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
