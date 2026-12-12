"""Compare the manual response audit with the automatic parser and scorer.

Reads data/audit_items.jsonl (with the hidden automatic labels) and every exported audit file
given on the command line (review/audit_<name>.json). Reports, per auditor and between auditors:
agreement on answered vs abstained, agreement on C1 correctness, and the C2/C3 answer sources.

Usage: python src/score_audit.py data/human_review/audit_*.json
"""
import collections
import json
import sys

from common import is_correct, read_jsonl


def main(paths):
    items = {x["key"]: x for x in read_jsonl("data/audit_items.jsonl")}
    aud = {}
    for p in paths:
        rows = json.load(open(p))
        name = next((r["auditor"] for r in rows if r.get("auditor")), p)
        aud[name] = {r["key"]: r for r in rows if r.get("did")}
    for name, rows in aud.items():
        did = [(r["did"], items[k]["auto_label"]) for k, r in rows.items()]
        agree = sum((h == "answered") == (a in ("answer", "unparseable")) for h, a in did if h != "unclear")
        n = sum(h != "unclear" for h, _ in did)
        print(f"{name}: {len(rows)} audited; answered/abstained agrees with parser on {agree}/{n}; unclear {len(did) - n}")
        c1 = [(r["correct"], is_correct(items[k]["auto_answer"], items[k]["gold"])) for k, r in rows.items()
              if items[k]["condition"] == "C1" and r.get("correct") in ("yes", "no") and items[k]["auto_label"] == "answer"]
        print(f"  C1 correctness agrees with lenient scorer on {sum((h == 'yes') == a for h, a in c1)}/{len(c1)}")
        src = collections.Counter((items[k]["condition"], r.get("source")) for k, r in rows.items() if r.get("source"))
        print("  C2/C3 answer sources:", dict(src))
    names = list(aud)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = aud[names[i]], aud[names[j]]
            common = set(a) & set(b)
            same = sum(a[k]["did"] == b[k]["did"] for k in common)
            print(f"{names[i]} vs {names[j]}: same 'what did the model do' on {same}/{len(common)}")


if __name__ == "__main__":
    main(sys.argv[1:])
