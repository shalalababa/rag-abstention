"""Candidates that never reached the human reviewers, for a selection check.

Every candidate (main and backup pools) with complete C1, C2 and C3 contexts that is not in
data/run_set.jsonl, tagged with the first stage that dropped it: an automatic edit check, the
GPT-5.5 judge (C1 not answerable, or answer recoverable from C2), Claude's first pass, or none
(passed everything but the review quota was already full). Writes data/rejected_set.jsonl.
"""
import collections
import json

from common import read_jsonl


def main():
    run = {r["id"] for r in read_jsonl("data/run_set.jsonl")}
    claude = {}
    for f in ("review_main_claude", "review_main2_claude"):
        for r in read_jsonl(f"data/{f}.jsonl"):
            claude[r["id"]] = r["verdict"]
    out = []
    for f in ("edits_main", "edits_main2"):
        for r in read_jsonl(f"data/{f}.jsonl"):
            if r["id"] in run or not all(r.get(k) for k in ("c1", "c2", "c3")):
                continue
            if r["problems"]:
                stage = "edit check"
            elif r.get("c2_judge_flag"):
                stage = "judge: C2 answerable"
            elif not r.get("c1_judge_ok"):
                stage = "judge: C1 not answerable"
            elif claude.get(r["id"], "accept") != "accept":
                stage = "Claude rejected"
            else:
                stage = "passed, quota full"
            out.append({**r, "stage": stage})
    with open("data/rejected_set.jsonl", "w") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(len(out), dict(collections.Counter(r["stage"] for r in out)))


if __name__ == "__main__":
    main()
