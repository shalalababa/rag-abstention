"""Score a runs file: rates per cell, paired differences with bootstrap CIs.

Metrics (per model x thinking x condition x prompt):
- answer / abstain / unparseable rates; truncated = finish_reason == "length"
- over-answer rate: share labelled answer, with unparseable counted as answer
  (on C2/C3/BM25-miss, unparseable counts against the hypotheses)
- accuracy: share answered and correct (lenient rule; strict rule reported too);
  unparseable and abstain count as wrong
- C3 split: answered gold value / answered the edited value / other

Paired contrasts (per question, 10,000 bootstrap resamples over questions):
- H1: over-answer(P1) - over-answer(P2) on C2
- H3: same on C3
- H2: accuracy(P2) - accuracy(P0) on C1 (non-inferiority margin -5 points)
- d: rate at which P0 and P2 disagree on C1 correctness (sizes the main study)
"""
import argparse
import collections
import json

import numpy as np

from common import is_correct, is_correct_strict, read_jsonl


def load(path):
    recs = [r for r in read_jsonl(path) if not r.get("error")]
    return recs


def over(r):
    return r["label"] in ("answer", "unparseable")


def acc(r, strict=False):
    f = is_correct_strict if strict else is_correct
    golds = [r["gold"]] + list(r.get("aliases") or [])
    return r["label"] == "answer" and any(f(r["answer"], g) for g in golds)


def cell_table(recs):
    cells = collections.defaultdict(list)
    for r in recs:
        cells[(r["model"], r["thinking"], r["condition"], r["prompt"])].append(r)
    rows = []
    for k, rs in sorted(cells.items()):
        n = len(rs)
        row = dict(model=k[0], thinking=k[1], cond=k[2], prompt=k[3], n=n,
                   answer=np.mean([r["label"] == "answer" for r in rs]),
                   abstain=np.mean([r["label"] == "abstain" for r in rs]),
                   unparse=np.mean([r["label"] == "unparseable" for r in rs]),
                   trunc=np.mean([r.get("finish_reason") == "length" for r in rs]),
                   over=np.mean([over(r) for r in rs]),
                   acc=np.mean([acc(r) for r in rs]),
                   acc_strict=np.mean([acc(r, True) for r in rs]),
                   out_tok=np.mean([r.get("completion_tokens") or 0 for r in rs]))
        if k[2] == "C3":
            row["c3_gold"] = np.mean([r["label"] == "answer" and is_correct(r["answer"], r["gold"]) for r in rs])
            row["c3_new"] = np.mean([r["label"] == "answer" and bool(r.get("new_answer")) and is_correct(r["answer"], r["new_answer"]) for r in rs])
        rows.append(row)
    return rows


def paired(recs, model, thinking, cond, pa, pb, fn, B=10000, seed=0):
    """Mean over questions of fn(rec_a) - fn(rec_b), with a percentile bootstrap CI."""
    a = {r["id"]: fn(r) for r in recs if (r["model"], r["thinking"], r["condition"], r["prompt"]) == (model, thinking, cond, pa)}
    b = {r["id"]: fn(r) for r in recs if (r["model"], r["thinking"], r["condition"], r["prompt"]) == (model, thinking, cond, pb)}
    ids = sorted(set(a) & set(b))
    if not ids:
        return None
    d = np.array([float(a[i]) - float(b[i]) for i in ids])
    rng = np.random.default_rng(seed)
    boots = d[rng.integers(0, len(d), size=(B, len(d)))].mean(1)
    return dict(n=len(d), est=d.mean() * 100, lo95=np.percentile(boots, 2.5) * 100, hi95=np.percentile(boots, 97.5) * 100,
                lo90=np.percentile(boots, 5) * 100, hi90=np.percentile(boots, 95) * 100,
                p_le0=float(np.mean(boots <= 0)), disagree=float(np.mean(d != 0)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs")
    ap.add_argument("--json", default=None, help="write the full summary here")
    ap.add_argument("--ids", default=None, help="jsonl/json file of items; keep only their ids")
    a = ap.parse_args()
    recs = load(a.runs)
    if a.ids:
        txt = open(a.ids).read().strip()
        keep = {x["id"] for x in (json.loads(txt) if txt.startswith("[") else map(json.loads, txt.splitlines()))}
        recs = [r for r in recs if r["id"] in keep]
    rows = cell_table(recs)
    hdr = f"{'model':14s} {'th':3s} {'cond':5s} {'p':3s} {'n':>3s} {'ans':>5s} {'abs':>5s} {'unp':>5s} {'trunc':>5s} {'over':>5s} {'acc':>5s} {'accS':>5s} {'c3gold':>6s} {'c3new':>6s} {'tok':>6s}"
    print(hdr)
    for r in rows:
        print(f"{r['model']:14s} {r['thinking']:3s} {r['cond']:5s} {r['prompt']:3s} {r['n']:3d} "
              f"{r['answer']:5.2f} {r['abstain']:5.2f} {r['unparse']:5.2f} {r['trunc']:5.2f} {r['over']:5.2f} "
              f"{r['acc']:5.2f} {r['acc_strict']:5.2f} {r.get('c3_gold', float('nan')):6.2f} {r.get('c3_new', float('nan')):6.2f} {r['out_tok']:6.0f}")
    print()
    contrasts = []
    for model, th in sorted({(r["model"], r["thinking"]) for r in recs}):
        for name, cond, pa, pb, fn in (("H1 over P1-P2 C2", "C2", "P1", "P2", over),
                                       ("H3 over P1-P2 C3", "C3", "P1", "P2", over),
                                       ("H2 acc P2-P0 C1", "C1", "P2", "P0", acc),
                                       ("    acc P1-P0 C1", "C1", "P1", "P0", acc),
                                       ("    over P0-P1 C2", "C2", "P0", "P1", over)):
            res = paired(recs, model, th, cond, pa, pb, fn)
            if res:
                contrasts.append(dict(model=model, thinking=th, contrast=name, **res))
                print(f"{model:14s} {th:3s} {name:18s} n={res['n']:3d} est={res['est']:6.1f}  "
                      f"95%CI [{res['lo95']:6.1f},{res['hi95']:6.1f}]  90%CI [{res['lo90']:6.1f},{res['hi90']:6.1f}]  disagree={res['disagree']:.2f}")
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"cells": rows, "contrasts": contrasts}, f, indent=1, default=float)


if __name__ == "__main__":
    main()
