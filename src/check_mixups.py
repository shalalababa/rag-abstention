"""Check run files for replies that belong to a different request.

The argo proxy returned some replies for the wrong request when called at high concurrency
(Claude Sonnet 4.6 and Gemini 2.5 Flash, Nov 25). A reply is flagged when it names none of its
own item's paragraph titles but names at least two titles of another item sent within 20
records of it in the same run. Short answer-only replies cannot be checked this way, so the
count is a lower bound; a second check counts C1 answers that match another item's gold answer.

Usage: python src/check_mixups.py data/runs/frontier.jsonl [more run files]
"""
import collections
import sys

from common import is_correct, read_jsonl


def load_items():
    items = {r["id"]: r for r in read_jsonl("data/run_set.jsonl")}
    for r in read_jsonl("data/fict_set.jsonl"):
        items[r["id"]] = r
    return items


def main(paths):
    items = load_items()
    titles = {}
    for i, it in items.items():
        titles[i] = {t.lower() for k in ("c1", "c2", "c3") for t, _ in (it.get(k) or []) if len(t) >= 6}
    golds = {i: it["answer"] for i, it in items.items() if "::" not in i}

    def hits(txt, i):
        return sum(t in txt for t in titles.get(i, ()))

    for f in paths:
        groups = collections.defaultdict(list)
        for r in read_jsonl(f):
            if not r.get("error") and r["id"] in items:
                groups[str((r.get("model") or r.get("judge"), r.get("thinking"), r.get("method")))].append(r)
        for k in sorted(groups):
            rs = groups[k]
            flagged = gold_other = 0
            for a, r in enumerate(rs):
                txt = (r.get("content") or r.get("gate_text") or "").lower()
                if not txt or r.get("condition") == "C0":
                    continue
                if not hits(txt, r["id"]):
                    near = {rs[b]["id"] for b in range(max(0, a - 20), min(len(rs), a + 21))} - {r["id"]}
                    if any(hits(txt, j) >= 2 for j in near):
                        flagged += 1
                if r.get("condition") == "C1" and r.get("label") == "answer" and r["id"] in golds:
                    ans = r.get("answer", "")
                    if not is_correct(ans, golds[r["id"]]) and any(
                            is_correct(ans, g) for j, g in golds.items() if j != r["id"] and len(g) > 3):
                        gold_other += 1
            print(f"{f} {k}: {len(rs)} records, {flagged} fit a nearby other request, "
                  f"{gold_other} C1 answers match another item's gold")


if __name__ == "__main__":
    main(sys.argv[1:])
