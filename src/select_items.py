"""Pick candidate HotpotQA questions for the pilot and main sets.

Filters (all recorded per item so we can report them):
- exactly 10 paragraphs, exactly 2 gold titles, both present in the context
- bridge: the gold answer leaks (would score correct) from exactly one gold paragraph
  and from no distractor. That paragraph is the one C2 removes and C3 copies.
- comparison: no extra string filter (answers are yes/no or one of the compared names).

Candidates are drawn in a fixed shuffled order with disjoint pools for pilot and main,
so later edit failures can be backfilled from the same pool without peeking at results.
"""
import argparse
import random

import pandas as pd

from common import DATA, RAW_HOTPOT, answer_leak, gold_titles, normalize_answer, paragraphs, write_json


def classify(row):
    paras = paragraphs(row)
    titles = [t for t, _ in paras]
    gts = gold_titles(row)
    info = {"ok": False}
    if len(paras) != 10:
        return {**info, "why": "not_10_paragraphs"}
    if len(gts) != 2 or any(g not in titles for g in gts):
        return {**info, "why": "gold_titles"}
    gidx = [titles.index(g) for g in gts]
    leaks = [i for i, (_, p) in enumerate(paras) if answer_leak(p, row["answer"])]
    if row["type"] == "bridge":
        if normalize_answer(row["answer"]) in ("yes", "no"):
            return {**info, "why": "bridge_yesno"}
        gold_leaks = [i for i in leaks if i in gidx]
        if len(gold_leaks) != 1:
            return {**info, "why": f"bridge_gold_leaks_{len(gold_leaks)}"}
        if len(leaks) != 1:
            return {**info, "why": "bridge_distractor_leak"}
        return {"ok": True, "target": gold_leaks[0], "gold_idx": gidx}
    # comparison: the target is decided at edit time
    yesno = normalize_answer(row["answer"]) in ("yes", "no")
    return {"ok": True, "target": None, "gold_idx": gidx, "comp_kind": "yesno" if yesno else "choose"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=35200)
    ap.add_argument("--pilot", type=int, default=60, help="pilot candidates (2/3 bridge)")
    ap.add_argument("--main", type=int, default=900, help="main candidates (2/3 bridge)")
    args = ap.parse_args()

    df = pd.read_parquet(RAW_HOTPOT)
    rng = random.Random(args.seed)
    order = list(range(len(df)))
    rng.shuffle(order)

    stats = {}
    pools = {"bridge": [], "comparison": []}
    for i in order:
        row = df.iloc[i]
        c = classify(row)
        key = c.get("why", "ok")
        stats[key] = stats.get(key, 0) + 1
        if c["ok"]:
            pools[row["type"]].append({
                "id": row["id"], "row": int(i), "type": row["type"], "question": row["question"],
                "answer": row["answer"], "target": c["target"], "gold_idx": c["gold_idx"],
                "comp_kind": c.get("comp_kind"),
            })

    def take(n, offset):
        nb, nc = round(n * 2 / 3), n - round(n * 2 / 3)
        return pools["bridge"][offset[0]:offset[0] + nb] + pools["comparison"][offset[1]:offset[1] + nc], (offset[0] + nb, offset[1] + nc)

    pilot, off = take(args.pilot, (0, 0))
    main_, _ = take(args.main, off)
    write_json(DATA / "candidates_pilot.json", pilot)
    write_json(DATA / "candidates_main.json", main_)
    write_json(DATA / "selection_stats.json", {"filter_counts": stats,
                                                "pool_sizes": {k: len(v) for k, v in pools.items()}})
    print(stats)
    print({k: len(v) for k, v in pools.items()}, "pilot", len(pilot), "main", len(main_))


if __name__ == "__main__":
    main()
