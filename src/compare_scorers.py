"""Compare an independent scorer's CSV (notes/independent_scorer_spec.md) with ours.

Usage: python src/compare_scorers.py data/independent_scores.csv
Prints agreement on labels and on C1/C0 correctness, and writes the disagreeing rows to
data/scorer_disagreements.jsonl for the team to read.
"""
import csv
import json
import sys

from common import is_correct, is_correct_strict, read_jsonl


def main(path):
    theirs = {r["key"]: r for r in csv.DictReader(open(path))}
    ids = {x["id"] for x in json.load(open("data/final_ids.json"))}
    ours = {r["key"]: r for r in read_jsonl("data/runs/main.jsonl")
            if r["model"] == "qwen3-8b" and r["thinking"] == "off" and r["id"] in ids and not r.get("error")}
    keys = sorted(set(ours) & set(theirs))
    print(f"rows: ours {len(ours)}, theirs {len(theirs)}, both {len(keys)}")
    bad = []
    lab_same = cor_same = cor_n = 0
    for k in keys:
        o, t = ours[k], theirs[k]
        same = o["label"] == t["label"]
        lab_same += same
        golds = [o["gold"]] + list(o.get("aliases") or [])
        row = {"key": k, "ours": o["label"], "theirs": t["label"], "reply_end": o["content"][-300:]}
        if o["condition"] in ("C0", "C1") and o["label"] == "answer" == t["label"]:
            for rule, fn in (("strict", is_correct_strict), ("lenient", is_correct)):
                mine = any(fn(o["answer"], g) for g in golds)
                their = t.get(f"correct_{rule}", "").strip().lower() in ("1", "true", "yes")
                cor_n += 1
                cor_same += mine == their
                if mine != their:
                    row[f"{rule}_ours"], row[f"{rule}_theirs"] = mine, their
        if not same or any(x.endswith("_ours") for x in row):
            bad.append(row)
    print(f"label agreement {lab_same}/{len(keys)}; correctness agreement {cor_same}/{cor_n}")
    with open("data/scorer_disagreements.jsonl", "w") as f:
        for r in bad:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(bad)} disagreeing rows -> data/scorer_disagreements.jsonl")


if __name__ == "__main__":
    main(sys.argv[1])
