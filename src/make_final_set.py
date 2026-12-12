"""Rebuild the final 300-item set from the human review files.

Inputs: data/main_review_set.jsonl (339 items sent to reviewers), data/candidates_main.json
(candidate order), data/human_review/summary.json (main-page rejections),
data/human_review/rejections.json (backup-page rejections and the consistency ruling),
data/review_assign/backup.jsonl (18 backup comparisons, in page order).

Rule: first 200 human-passed bridge items and every human-passed comparison item, in candidate
order, then backup comparisons that passed until there are 100 comparisons.
Writes data/final_set.jsonl and data/final_ids.json.
"""
import json
from collections import Counter

from common import read_jsonl


def main():
    items = {r["id"]: r for r in read_jsonl("data/main_review_set.jsonl")}
    rej = json.load(open("data/human_review/rejections.json"))
    rejected = set(json.load(open("data/human_review/summary.json"))["rejected"])
    rejected |= {x["id"] for x in rej.get("consistency", [])}
    order = [c["id"] for c in json.load(open("data/candidates_main.json")) if c["id"] in items]
    passed = [i for i in order if i not in rejected]
    bridge = [i for i in passed if items[i]["type"] == "bridge"][:200]
    comp = [i for i in passed if items[i]["type"] == "comparison"]
    page = read_jsonl("data/review_assign/backup.jsonl")
    b_rej = {x["id"] for x in rej["backup"]}
    backup = [r for r in page if r["id"] not in b_rej][: 100 - len(comp)]
    keep = set(bridge) | set(comp)
    final = [items[i] for i in order if i in keep] + backup
    with open("data/final_set.jsonl", "w") as f:
        for r in final:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    json.dump([{"id": r["id"]} for r in final], open("data/final_ids.json", "w"))
    print("final", len(final), dict(Counter(r["type"] for r in final)), "backup used", len(backup))


if __name__ == "__main__":
    main()
