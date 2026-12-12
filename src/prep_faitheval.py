"""FaithEval (Ming et al., 2025) as an outside test: its inconsistent and unanswerable splits.

Inconsistent: two documents, the original and an edited copy that supports a different answer.
We keep items where the first document contains only the original answer and the second only the
new one (about 70% of the split), so we can also build a one-document control (FE_S, the original
document alone, answerable). FE_I shows both documents in a random order. Unanswerable: one passage
with the answer sentence removed (FE_U). The HotpotQA subset is left out since our items come from
HotpotQA. 33 items per remaining subset (9 subsets, 297 per split), sampled with seed 35200.

Writes data/faitheval_inc.jsonl (conditions FE_I, FE_S) and data/faitheval_una.jsonl (FE_U).
"""
import json
import random

import pandas as pd

from common import DATA, normalize_answer

PER_SUBSET = 33


def contains(text, span):
    return f" {normalize_answer(span)} " in f" {normalize_answer(text)} "


def main():
    rng = random.Random(35200)
    inc = pd.read_parquet(DATA / "raw/faitheval/inconsistent.parquet")
    una = pd.read_parquet(DATA / "raw/faitheval/unanswerable.parquet")
    out_inc, out_una = [], []
    for sub in sorted(set(inc.subset) - {"HotpotQA"}):
        rows = []
        for _, r in inc[inc.subset == sub].iterrows():
            docs = [x.strip() for x in r.context.split("Document:") if x.strip()]
            old, new = str(r.answers[0]), str(r.answers[1])
            if len(docs) == 2 and contains(docs[0], old) and not contains(docs[0], new) \
                    and contains(docs[1], new) and not contains(docs[1], old):
                rows.append((r, docs, old, new))
        for r, docs, old, new in rng.sample(rows, PER_SUBSET):
            pair = [("", docs[0]), ("", docs[1])]
            swapped = rng.random() < 0.5
            out_inc.append({"id": f"fe:{r.qid}", "type": "faitheval", "subset": sub, "question": r.question,
                            "answer": old, "c3_edit": {"new_answer": new}, "fe_s": [("", docs[0])],
                            "fe_i": pair[::-1] if swapped else pair, "swapped": swapped})
    for sub in sorted(set(una.subset) - {"HotpotQA"}):
        rows = una[una.subset == sub]
        for i in rng.sample(range(len(rows)), PER_SUBSET):
            r = rows.iloc[i]
            out_una.append({"id": f"feu:{r.qid}", "type": "faitheval", "subset": sub, "question": r.question,
                            "answer": "", "fe_u": [("", r.context.strip())]})
    for name, rows in (("faitheval_inc", out_inc), ("faitheval_una", out_una)):
        with open(DATA / f"{name}.jsonl", "w") as f:
            for x in rows:
                f.write(json.dumps(x) + "\n")
        print(name, len(rows))


if __name__ == "__main__":
    main()
