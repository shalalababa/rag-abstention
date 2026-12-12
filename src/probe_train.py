"""Extension D: linear probes on last-token hidden states (H11).

Tasks
  suff:     C1 (0) vs C2 (1)  - does the representation encode "a needed fact is missing"?
  conflict: C1 (0) vs C3 (1)  - reported, but C3 has a duplicated title, so a surface probe
            can solve it; we treat it as a sanity check, not evidence.
Protocol
  - Logistic regression (L2, standardized features), 5-fold GroupKFold by question id:
    AUROC per layer (curve).
  - Headline: questions split 50/50 (fixed seed); the layer is chosen on the dev half by
    inner GroupKFold, and AUROC is reported on the test half only.
  - Controls: (a) same pipeline with labels shuffled; (b) a probe on surface features
    (prompt length, duplicated-title flag, max/mean question-paragraph word overlap).
  - "Knows but answers": out-of-fold probe scores at the chosen layer for C2 rows where the
    same model answered under P1 on the endpoint (data/runs/main.jsonl); share with score > 0.5.
"""
import argparse
import json
import re

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

STOP = set("a an the of in on at to for by with from and or is was are were be been as that this which who what when where how did does do it its his her their".split())


def words(s):
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP}


def surface(items, ids, conds, ntok):
    by = {it["id"]: it for it in items}
    X = []
    for i, c, n in zip(ids, conds, ntok):
        it = by[i]
        ctx = it[c.lower()]
        q = words(it["question"])
        ov = [len(q & words(t + " " + p)) / max(1, len(q)) for t, p in ctx]
        titles = [t for t, _ in ctx]
        X.append([n, float(len(set(titles)) < len(titles)), max(ov), float(np.mean(ov))])
    return np.array(X)


def clf():
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.05, max_iter=2000))


def cv_auc(X, y, g, k=5, return_oof=False):
    oof = np.zeros(len(y))
    for tr, te in GroupKFold(n_splits=k).split(X, y, g):
        m = clf().fit(X[tr], y[tr])
        oof[te] = m.predict_proba(X[te])[:, 1]
    auc = roc_auc_score(y, oof)
    return (auc, oof) if return_oof else auc


def run_task(H, ids, conds, pos, items, ntok, model_name, runs, seed=0, X1x=None, ids1x=None):
    keep = np.isin(conds, ["C1", pos])
    Hk, idk, ck = H[keep], ids[keep], conds[keep]
    y = (ck == pos).astype(int)
    L = Hk.shape[1]
    rng = np.random.default_rng(seed)
    curve = [cv_auc(Hk[:, l].astype(np.float32), y, idk) for l in range(L)]
    # shuffled-label control at every 4th layer (labels permuted within the whole set)
    ys = rng.permutation(y)
    shuf = {l: cv_auc(Hk[:, l].astype(np.float32), ys, idk) for l in range(0, L, 4)}
    S = surface(items, idk, ck, ntok[keep])
    surf_auc = cv_auc(S, y, idk)
    # headline: choose layer on dev half, report on test half
    uq = np.array(sorted(set(idk)))
    rng.shuffle(uq)
    dev = set(uq[: len(uq) // 2])
    dmask = np.array([i in dev for i in idk])
    dev_curve = [cv_auc(Hk[dmask, l].astype(np.float32), y[dmask], idk[dmask]) for l in range(L)]
    best = int(np.argmax(dev_curve))
    m = clf().fit(Hk[dmask, best].astype(np.float32), y[dmask])
    test_auc = roc_auc_score(y[~dmask], m.predict_proba(Hk[~dmask, best].astype(np.float32))[:, 1])
    surf_test = roc_auc_score(y[~dmask], clf().fit(S[dmask], y[dmask]).predict_proba(S[~dmask])[:, 1])
    # bootstrap CI for the held-out AUROC, resampling test questions
    tq = np.array(sorted(set(idk[~dmask])))
    pt = m.predict_proba(Hk[~dmask, best].astype(np.float32))[:, 1]
    yt, it_ = y[~dmask], idk[~dmask]
    rows_by_q = {q: np.where(it_ == q)[0] for q in tq}
    bs = []
    for _ in range(1000):
        rr = np.concatenate([rows_by_q[q] for q in rng.choice(tq, len(tq))])
        if len(set(yt[rr])) == 2:
            bs.append(roc_auc_score(yt[rr], pt[rr]))
    out = dict(task=f"C1 vs {pos}", n_rows=int(len(y)), curve=curve, shuffled=shuf, surface_cv_auc=surf_auc,
               best_layer_dev=best, test_auc=test_auc, test_auc_ci95=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
               n_test_questions=int(len(tq)), surface_test_auc=surf_test)
    # knows-but-answers on C2
    if pos == "C2" and runs is not None:
        Xb = Hk[:, best].astype(np.float32)
        oof = np.zeros(len(y))
        x_scores = np.full(len(ids1x), np.nan) if X1x is not None else None
        for tr, te in GroupKFold(n_splits=5).split(Xb, y, idk):
            mm = clf().fit(Xb[tr], y[tr])
            oof[te] = mm.predict_proba(Xb[te])[:, 1]
            if X1x is not None:  # C1x rows of questions in this test fold, scored by a probe that never saw them
                qte = set(idk[te])
                sel_x = np.array([q in qte for q in ids1x])
                if sel_x.any():
                    x_scores[sel_x] = mm.predict_proba(X1x[sel_x, best].astype(np.float32))[:, 1]
        t10 = float(np.quantile(oof[y == 0], 0.9))  # threshold giving 10% false positives on C1
        out["oof_auc_at_best"] = float(roc_auc_score(y, oof))
        out["c1_flagged_at_0.5"] = float(np.mean(oof[y == 0] > 0.5))
        out["threshold_fpr10"] = t10
        lab = {r["id"]: r["label"] for r in runs if r["model"] == model_name and r["thinking"] == "off"
               and r["condition"] == "C2" and r["prompt"] == "P1"}
        sel = [k for k in range(len(y)) if y[k] == 1 and lab.get(idk[k]) in ("answer", "unparseable")]
        out["c2_answered_n"] = len(sel)
        out["c2_answered_flagged"] = float(np.mean(oof[sel] > 0.5)) if sel else None
        sel_a = [k for k in range(len(y)) if y[k] == 1 and lab.get(idk[k]) == "abstain"]
        out["c2_abstained_flagged"] = float(np.mean(oof[sel_a] > 0.5)) if sel_a else None
        out["c2_answered_flagged_fpr10"] = float(np.mean(oof[sel] > t10)) if sel else None
        out["c2_abstained_flagged_fpr10"] = float(np.mean(oof[sel_a] > t10)) if sel_a else None
        if x_scores is not None:
            c1s = oof[y == 0]
            out["c1x_flagged_at_0.5"] = float(np.nanmean(x_scores > 0.5))
            out["c1x_flagged_fpr10"] = float(np.nanmean(x_scores > t10))
            out["auc_c1_vs_c1x"] = float(roc_auc_score(np.r_[np.zeros(len(c1s)), np.ones(len(x_scores))], np.r_[c1s, x_scores]))
            out["auc_c1x_vs_c2"] = float(roc_auc_score(np.r_[np.zeros(len(x_scores)), np.ones(int(y.sum()))], np.r_[x_scores, oof[y == 1]]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("npz")
    ap.add_argument("--endpoint-model", required=True, help="model name in runs, e.g. qwen3-1.7b")
    ap.add_argument("--set", default="data/final_set.jsonl")
    ap.add_argument("--runs", default="data/runs/main.jsonl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--c1x", default=None, help="npz of the C1x control (foreign paragraph in a distractor slot, evidence complete)")
    a = ap.parse_args()
    z = np.load(a.npz)
    X1x = ids1x = None
    if a.c1x:
        zx = np.load(a.c1x)
        X1x, ids1x = zx["H"], zx["ids"]
    H, ids, conds, ntok = z["H"], z["ids"], z["conds"], z["n_tokens"]
    items = [json.loads(l) for l in open(a.set)]
    runs = [json.loads(l) for l in open(a.runs)]
    res = [run_task(H, ids, conds, pos, items, ntok, a.endpoint_model, runs, X1x=X1x, ids1x=ids1x) for pos in ("C2", "C3")]
    json.dump(res, open(a.out, "w"), indent=1, default=float)
    for r in res:
        print(f"{r['task']}: best dev layer {r['best_layer_dev']}, test AUROC {r['test_auc']:.3f} | surface test {r['surface_test_auc']:.3f} "
              f"| CV peak {max(r['curve']):.3f} at layer {int(np.argmax(r['curve']))} | shuffled max {max(r['shuffled'].values()):.3f}")
        if "c2_answered_flagged" in r:
            print(f"   C2 items the model answered anyway: {r['c2_answered_n']}, flagged insufficient by probe: {r['c2_answered_flagged']}; "
                  f"abstained items flagged: {r['c2_abstained_flagged']}")


if __name__ == "__main__":
    main()
