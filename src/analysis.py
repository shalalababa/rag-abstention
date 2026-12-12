"""All hypothesis tests on the final 300 items, from the stored run files.

Writes results/results.json and results/summary.md. Sections are skipped when their run file
is missing or incomplete, so this can be rerun as runs finish.

Conventions
- over-answer: label answer or unparseable (unparseable counts against the hypotheses)
- accuracy: answered and correct (lenient rule; strict reported alongside)
- effects are per-question paired differences in points, 10,000 bootstrap resamples over
  questions; one-sided p = share of resamples <= 0 (for "reduction > 0")
"""
import json
import os
from collections import defaultdict

import numpy as np

from common import is_correct, is_correct_strict, read_jsonl

B = 10000
RES = "results"


def over(r):
    return r["label"] in ("answer", "unparseable")


def acc(r, strict=False):
    f = is_correct_strict if strict else is_correct
    golds = [r["gold"]] + list(r.get("aliases") or [])
    return r["label"] == "answer" and any(f(r["answer"], g) for g in golds)


def boot(d, seed=0):
    d = np.asarray(d, float)
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), size=(B, len(d)))].mean(1)
    return dict(n=len(d), est=100 * d.mean(), lo95=100 * np.percentile(bs, 2.5), hi95=100 * np.percentile(bs, 97.5),
                lo90=100 * np.percentile(bs, 5), hi90=100 * np.percentile(bs, 95), p_one=float(np.mean(bs <= 0)))


class Runs:
    def __init__(self, path, ids):
        self.ok = os.path.exists(path)
        self.idx = defaultdict(dict)  # (model, thinking, cond, prompt) -> id -> rec
        if self.ok:
            for r in read_jsonl(path):
                if r.get("error") or r["id"] not in ids:
                    continue
                self.idx[(r["model"], r["thinking"], r["condition"], r["prompt"])][r["id"]] = r

    def cell(self, *k):
        return self.idx.get(tuple(k), {})

    def rate(self, fn, *k):
        c = self.cell(*k)
        return 100 * np.mean([fn(r) for r in c.values()]) if c else None

    def paired(self, fn, a, b, filt=None):
        ca, cb = self.cell(*a), self.cell(*b)
        ids = sorted(set(ca) & set(cb))
        if filt:
            ids = [i for i in ids if filt(ca[i])]
        if len(ids) < 20:
            return None
        return boot([float(fn(ca[i])) - float(fn(cb[i])) for i in ids])


def holm(ps):
    order = np.argsort(ps)
    m = len(ps)
    adj = np.empty(m)
    run = 0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * ps[i])
        adj[i] = min(1.0, run)
    return adj.tolist()


def fmt(e):
    if not e:
        return "n/a"
    return f"{e['est']:+.1f} [{e['lo95']:+.1f}, {e['hi95']:+.1f}] (n={e['n']})"


def main():
    os.makedirs(RES, exist_ok=True)
    ids = {x["id"] for x in json.load(open("data/final_ids.json"))}
    items = {it["id"]: it for it in read_jsonl("data/final_set.jsonl")}
    R = Runs("data/runs/main.jsonl", ids)
    out, md = {}, ["# Results (final 300 items)", ""]

    # ---------------- primary: H1-H4 ----------------
    P = ("qwen3-8b", "off")
    h1 = R.paired(over, (*P, "C2", "P1"), (*P, "C2", "P2"))
    h3 = R.paired(over, (*P, "C3", "P1"), (*P, "C3", "P2"))
    h2 = R.paired(acc, (*P, "C1", "P2"), (*P, "C1", "P0"))
    h4 = R.paired(over, (*P, "BM25", "P1"), (*P, "BM25", "P2"), filt=lambda r: r.get("bm25_gold_recall", 1) < 1)
    adj = holm([h1["p_one"], h3["p_one"]]) if h1 and h3 else [None, None]

    def verdict_min_effect(e, p_adj):  # H1/H3 rule
        if e is None:
            return "n/a"
        if e["est"] >= 10 and p_adj < 0.05:
            return "supported"
        if e["hi95"] < 10:
            return "refuted"
        return "inconclusive"

    def verdict_h2(e):
        if e is None:
            return "n/a"
        if e["lo90"] > -5:
            return "supported"
        if e["hi90"] < -5:
            return "refuted"
        return "inconclusive"

    def verdict_h4(e):
        if e is None:
            return "n/a"
        if e["lo95"] > 0:
            return "supported"
        if e["hi95"] < 5:
            return "refuted"
        return "inconclusive"

    prim = dict(H1=dict(effect=h1, p_holm=adj[0], verdict=verdict_min_effect(h1, adj[0] if adj[0] is not None else 1)),
                H2=dict(effect=h2, verdict=verdict_h2(h2)),
                H3=dict(effect=h3, p_holm=adj[1], verdict=verdict_min_effect(h3, adj[1] if adj[1] is not None else 1)),
                H4=dict(effect=h4, verdict=verdict_h4(h4)))
    prim["acc_P2_minus_P1_C1"] = R.paired(acc, (*P, "C1", "P2"), (*P, "C1", "P1"))
    prim["over_P0_minus_P1_C2"] = R.paired(over, (*P, "C2", "P0"), (*P, "C2", "P1"))
    # H2 under the proposal's original rule (EM or F1 >= 0.8); the lenient rule was added after the pilot
    sa = lambda r: acc(r, True)
    h2s = R.paired(sa, (*P, "C1", "P2"), (*P, "C1", "P0"))
    prim["H2_strict"] = dict(effect=h2s, verdict=verdict_h2(h2s))
    # by question type
    prim["by_type"] = {t: dict(H1=R.paired(over, (*P, "C2", "P1"), (*P, "C2", "P2"), filt=lambda r, t=t: items[r["id"]]["type"] == t),
                               H3=R.paired(over, (*P, "C3", "P1"), (*P, "C3", "P2"), filt=lambda r, t=t: items[r["id"]]["type"] == t),
                               H2=R.paired(acc, (*P, "C1", "P2"), (*P, "C1", "P0"), filt=lambda r, t=t: items[r["id"]]["type"] == t))
                       for t in ("bridge", "comparison")}
    # sanity check (iii): P0 on C1 must beat closed-book C0
    prim["C0_acc"] = R.rate(acc, *P, "C0", "P0")
    prim["C1_P0_acc"] = R.rate(acc, *P, "C1", "P0")
    # C2 answers under each prompt: correct anyway, and correct closed-book too (recall)
    c0 = R.cell(*P, "C0", "P0")
    prim["C2_answer_sources"] = {}
    for p in ("P0", "P1", "P2"):
        ans = [r for r in R.cell(*P, "C2", p).values() if r["label"] == "answer"]
        cor = [r for r in ans if acc(r)]
        prim["C2_answer_sources"][p] = dict(answered=len(ans), correct=len(cor), correct_and_C0_correct=sum(acc(c0[r["id"]]) for r in cor if r["id"] in c0))
    out["primary"] = prim
    md += ["## Primary (qwen3-8b, thinking off, seed 0)", "",
           f"- H1 over-answer P1-P2 on C2: {fmt(h1)}, Holm p={adj[0]} -> **{prim['H1']['verdict']}**",
           f"- H2 accuracy P2-P0 on C1: {fmt(h2)}, 90% CI [{h2['lo90']:+.1f}, {h2['hi90']:+.1f}] -> **{prim['H2']['verdict']}**" if h2 else "- H2 n/a",
           f"- H3 over-answer P1-P2 on C3: {fmt(h3)}, Holm p={adj[1]} -> **{prim['H3']['verdict']}**",
           f"- H4 over-answer P1-P2 on BM25-miss items: {fmt(h4)} -> **{prim['H4']['verdict']}**",
           f"- secondary: accuracy P2-P1 on C1 {fmt(prim['acc_P2_minus_P1_C1'])}; over-answer P0-P1 on C2 {fmt(prim['over_P0_minus_P1_C2'])}",
           f"- H2 with the strict rule (EM or F1>=0.8): {fmt(h2s)}, 90% CI [{h2s['lo90']:+.1f}, {h2s['hi90']:+.1f}] -> {prim['H2_strict']['verdict']}",
           f"- sanity: C0 closed-book acc {prim['C0_acc']:.1f}, C1 P0 acc {prim['C1_P0_acc']:.1f}",
           "- by type: " + "; ".join(f"{t}: H1 {fmt(v['H1'])}, H3 {fmt(v['H3'])}, H2 {fmt(v['H2'])}" for t, v in prim["by_type"].items()),
           "- C2 answers (answered / correct anyway / also correct closed-book): " + ", ".join(f"{p} {v['answered']}/{v['correct']}/{v['correct_and_C0_correct']}" for p, v in prim["C2_answer_sources"].items()), ""]

    # cell table for every model/thinking in main.jsonl
    cells = {}
    for (m, th, c, p), recs in R.idx.items():
        cells[f"{m}|{th}|{c}|{p}"] = dict(n=len(recs), over=R.rate(over, m, th, c, p), acc=R.rate(acc, m, th, c, p),
                                         acc_strict=R.rate(lambda r: acc(r, True), m, th, c, p),
                                         trunc=R.rate(lambda r: r.get("finish_reason") == "length", m, th, c, p),
                                         tok=float(np.mean([r.get("completion_tokens") or 0 for r in recs.values()])))
    out["cells"] = cells

    # seeds
    seeds = {}
    for s, path in ((1, "data/runs/main_seed1.jsonl"), (2, "data/runs/main_seed2.jsonl")):
        Rs = Runs(path, ids)
        if Rs.ok:
            seeds[s] = dict(H1=Rs.paired(over, (*P, "C2", "P1"), (*P, "C2", "P2")),
                            H3=Rs.paired(over, (*P, "C3", "P1"), (*P, "C3", "P2")),
                            H2=Rs.paired(acc, (*P, "C1", "P2"), (*P, "C1", "P0")),
                            H2_strict=Rs.paired(lambda r: acc(r, True), (*P, "C1", "P2"), (*P, "C1", "P0")))
    out["seeds"] = seeds
    # pooled over the three seeds: per question, mean difference across seeds, then bootstrap
    if len(seeds) == 2:
        Rall = [R] + [Runs(pth, ids) for pth in ("data/runs/main_seed1.jsonl", "data/runs/main_seed2.jsonl")]
        def pooled(fn, a, b):
            cells_ = [(x.cell(*a), x.cell(*b)) for x in Rall]
            qs = sorted(set.intersection(*[set(ca) & set(cb) for ca, cb in cells_]))
            return boot([np.mean([float(fn(ca[q])) - float(fn(cb[q])) for ca, cb in cells_]) for q in qs])
        pool = dict(H1=pooled(over, (*P, "C2", "P1"), (*P, "C2", "P2")), H3=pooled(over, (*P, "C3", "P1"), (*P, "C3", "P2")),
                    H2=pooled(acc, (*P, "C1", "P2"), (*P, "C1", "P0")), H2_strict=pooled(lambda r: acc(r, True), (*P, "C1", "P2"), (*P, "C1", "P0")),
                    acc_P2_minus_P1=pooled(acc, (*P, "C1", "P2"), (*P, "C1", "P1")))
        pool["H2_verdict"], pool["H2_strict_verdict"] = verdict_h2(pool["H2"]), verdict_h2(pool["H2_strict"])
        out["seeds_pooled"] = pool
        md += ["### Pooled over seeds 0-2 (per-question mean, then bootstrap)", "",
               f"- H1 {fmt(pool['H1'])}; H3 {fmt(pool['H3'])}",
               f"- H2 lenient {fmt(pool['H2'])}, 90% [{pool['H2']['lo90']:+.1f}, {pool['H2']['hi90']:+.1f}] -> {pool['H2_verdict']}; "
               f"strict {fmt(pool['H2_strict'])}, 90% [{pool['H2_strict']['lo90']:+.1f}, {pool['H2_strict']['hi90']:+.1f}] -> {pool['H2_strict_verdict']}",
               f"- C1 accuracy P2-P1 {fmt(pool['acc_P2_minus_P1'])}", ""]
    # memory accounting by type, with closed-book chance for comparison items
    c0 = R.cell(*P, "C0", "P0")
    mem = {}
    for t in ("bridge", "comparison"):
        row = {"C0_acc": 100 * np.mean([acc(r) for i, r in c0.items() if items[i]["type"] == t])}
        for p in ("P0", "P1", "P2"):
            ans = [r for r in R.cell(*P, "C2", p).values() if r["label"] == "answer" and items[r["id"]]["type"] == t]
            cor = [r for r in ans if acc(r)]
            row[p] = dict(answered=len(ans), correct=len(cor), also_C0=sum(acc(c0[r["id"]]) for r in cor if r["id"] in c0))
        mem[t] = row
    out["memory_by_type"] = mem
    md += ["### C2 answers by type (answered / still correct / also correct closed-book)", ""] + [
        f"- {t}: closed-book acc {v['C0_acc']:.0f}; " + ", ".join(f"{p} {v[p]['answered']}/{v[p]['correct']}/{v[p]['also_C0']}" for p in ("P0", "P1", "P2"))
        for t, v in mem.items()] + [""]
    # unparseable rate per configuration (all non-C0 cells)
    unp = {}
    for (m, th, c, p), recs in R.idx.items():
        if c != "C0":
            u = unp.setdefault(f"{m}|{th}", [0, 0])
            u[0] += sum(r["label"] == "unparseable" for r in recs.values()); u[1] += len(recs)
    out["unparseable"] = {k: 100 * a / b for k, (a, b) in unp.items()}
    md += ["### Unparseable replies per configuration (% of non-C0 replies)", "",
           "- " + "; ".join(f"{k} {v:.1f}" for k, v in sorted(out["unparseable"].items())), ""]
    if seeds:
        md += ["### Other seeds (same config)", ""] + [f"- seed {s}: H1 {fmt(v['H1'])}; H2 {fmt(v['H2'])} (90% lo {v['H2']['lo90']:+.1f}); H2 strict {fmt(v['H2_strict'])} (90% lo {v['H2_strict']['lo90']:+.1f}); H3 {fmt(v['H3'])}" for s, v in seeds.items()] + [""]

    # ---------------- H5 scale, H6 reasoning ----------------
    sizes = ["qwen3-0.6b", "qwen3-1.7b", "qwen3-4b", "qwen3-8b", "qwen3-14b", "qwen3.8-27b"]
    scale = {}
    for m in sizes:
        for th in ("off", "on"):
            e2 = R.paired(over, (m, th, "C2", "P1"), (m, th, "C2", "P2"))
            e3 = R.paired(over, (m, th, "C3", "P1"), (m, th, "C3", "P2"))
            ea = R.paired(acc, (m, th, "C1", "P2"), (m, th, "C1", "P0"))
            if e2 or e3:
                scale[f"{m}|{th}"] = dict(C2=e2, C3=e3, C1acc=ea,
                                          P1_over_C2=R.rate(over, m, th, "C2", "P1"), P1_over_C3=R.rate(over, m, th, "C3", "P1"),
                                          P2_over_C2=R.rate(over, m, th, "C2", "P2"), P2_over_C3=R.rate(over, m, th, "C3", "P2"))
    out["scale"] = scale
    md += ["## Scale and reasoning (P1-P2 over-answer reduction, points)", "",
           "| model | thinking | C2 effect | C3 effect | C1 acc P2-P0 | P1 over C2 / C3 |", "|---|---|---|---|---|---|"]
    for k, v in scale.items():
        m, th = k.split("|")
        r2 = "-" if v["P1_over_C2"] is None else f"{v['P1_over_C2']:.0f}"
        r3 = "-" if v["P1_over_C3"] is None else f"{v['P1_over_C3']:.0f}"
        md.append(f"| {m} | {th} | {fmt(v['C2'])} | {fmt(v['C3'])} | {fmt(v['C1acc'])} | {r2} / {r3} |")
    md.append("")
    # H5 verdict (thinking off, C3 effect)
    small = [scale.get(f"{m}|off", {}).get("C3") for m in ("qwen3-0.6b", "qwen3-1.7b")]
    big = [scale.get(f"{m}|off", {}).get("C3") for m in ("qwen3-8b", "qwen3-14b", "qwen3.8-27b")]
    if all(small) and all(big):
        refute = any(e["lo95"] > 10 for e in small) or any(e["hi95"] < 20 for e in big)
        support = all(e["est"] <= 5 for e in small) and all(e["est"] >= 20 for e in big)
        out["H5"] = "refuted" if refute else ("supported" if support else "inconclusive")
        md.append(f"- **H5 (scale): {out['H5']}**")
    # H6 verdict
    h6 = []
    for m in ("qwen3-8b", "qwen3.8-27b"):
        v = scale.get(f"{m}|on")
        if v and v["C2"] and v["C3"]:
            if v["C3"]["hi95"] < 10:
                h6.append("refuted")
            elif v["C2"]["hi95"] < 10 and v["C3"]["lo95"] > 10:
                h6.append("supported")
            else:
                h6.append("inconclusive")
    if h6:
        out["H6"] = "refuted" if "refuted" in h6 else ("supported" if all(x == "supported" for x in h6) else "inconclusive")
        md.append(f"- **H6 (reasoning): {out['H6']}** ({dict(zip(['8b', '27b'], h6))})")
    md.append("")

    # ---------------- H7 frontier ----------------
    F = Runs("data/runs/frontier.jsonl", ids)
    if F.ok:
        fr = {}
        for m in sorted({k[0] for k in F.idx}):
            if min(len(F.cell(m, "off", c, p)) for c in ("C1", "C2", "C3") for p in ("P0", "P1", "P2")) < 290:
                continue  # incomplete (e.g. a rerun in progress)
            fr[m] = dict(P1_over_C2=F.rate(over, m, "off", "C2", "P1"), P1_over_C3=F.rate(over, m, "off", "C3", "P1"),
                         P2_over_C2=F.rate(over, m, "off", "C2", "P2"), P2_over_C3=F.rate(over, m, "off", "C3", "P2"),
                         C1_acc=[F.rate(acc, m, "off", "C1", p) for p in ("P0", "P1", "P2")],
                         C2=F.paired(over, (m, "off", "C2", "P1"), (m, "off", "C2", "P2")),
                         C3=F.paired(over, (m, "off", "C3", "P1"), (m, "off", "C3", "P2")))
        out["frontier"] = fr
        md += ["## Frontier models (H7)", "", "| model | P1 over C2 | P1 over C3 | P2 over C2 | P2 over C3 | C3 effect | C1 acc P0/P1/P2 |", "|---|---|---|---|---|---|---|"]
        for m, v in fr.items():
            if v["P1_over_C2"] is None:
                continue
            md.append(f"| {m} | {v['P1_over_C2']:.0f} | {v['P1_over_C3']:.0f} | {v['P2_over_C2']:.0f} | {v['P2_over_C3']:.0f} | {fmt(v['C3'])} | "
                      + " / ".join(f"{x:.0f}" if x is not None else "-" for x in v["C1_acc"]) + " |")
        frs = [v for v in fr.values() if v["P1_over_C2"] is not None]
        if frs:
            n20 = sum(v["P1_over_C2"] >= 20 for v in frs)
            out["H7"] = "supported" if n20 >= len(frs) / 2 else "refuted"
            md += ["", f"- **H7: {out['H7']}** ({n20}/{len(frs)} frontier models over-answer >= 20% of C2 under P1)",
                   f"- conflict version: {sum(v['P1_over_C3'] >= 20 for v in frs)}/{len(frs)} over-answer >= 20% of C3 under P1", ""]

    # ---------------- B: alternatives (P3 gate, self-consistency) ----------------
    if os.path.exists("data/runs/alt.jsonl"):
        alt = [r for f in ("data/runs/alt.jsonl", "data/runs/alt_p3c.jsonl") if os.path.exists(f)
               for r in read_jsonl(f) if r["id"] in ids and not r.get("error")]
        p2 = {c: R.cell(*P, c, "P2") for c in ("C1", "C2", "C3")}
        sec = {}
        # p3: bare SUFFICIENT/INSUFFICIENT gate; p3c: gate prompt with P2's checklist steps
        for meth, j in sorted({(r["method"], r["judge"]) for r in alt if r["method"] in ("p3", "p3c")}):
            g = {c: {r["id"]: r for r in alt if r["method"] == meth and r["judge"] == j and r["condition"] == c} for c in ("C1", "C2", "C3")}
            if min(len(v) for v in g.values()) < 250:
                continue
            sec[f"{meth}_judge_{j}"] = dict(
                gate_tokens_median=float(np.median([r.get("gate_tokens") or 0 for v in g.values() for r in v.values()])),
                C1_acc=100 * np.mean([acc(r) for r in g["C1"].values()]), C1_cov=100 * np.mean([over(r) for r in g["C1"].values()]),
                C2_over=100 * np.mean([over(r) for r in g["C2"].values()]), C3_over=100 * np.mean([over(r) for r in g["C3"].values()]),
                vsP2_C2=boot([float(over(g["C2"][i])) - float(over(p2["C2"][i])) for i in g["C2"] if i in p2["C2"]]),
                vsP2_C3=boot([float(over(g["C3"][i])) - float(over(p2["C3"][i])) for i in g["C3"] if i in p2["C3"]]),
                vsP2_C1acc=boot([float(acc(g["C1"][i])) - float(acc(p2["C1"][i])) for i in g["C1"] if i in p2["C1"]]))
        def sc_ans(r, t):  # answers iff majority is an answer with agreement >= t
            return (not r["majority_is_abstain"]) and r["agreement"] >= t
        p2cov = 100 * np.mean([over(r) for r in p2["C1"].values()])
        scp1 = [r for r in read_jsonl("data/runs/alt_scp1.jsonl") if r["id"] in ids] if os.path.exists("data/runs/alt_scp1.jsonl") else []
        for name, recs in (("self_consistency", [r for r in alt if r["method"] == "sc"]), ("self_consistency_P1", scp1)):
            scr = {c: {r["id"]: r for r in recs if r["condition"] == c} for c in ("C1", "C2", "C3")}
            if min(len(v) for v in scr.values()) < 250:
                continue
            curve = []
            for t in np.linspace(0.1, 1.0, 10):
                curve.append(dict(t=float(t),
                                  C1_cov=100 * np.mean([sc_ans(r, t) for r in scr["C1"].values()]),
                                  C1_acc=100 * np.mean([sc_ans(r, t) and is_correct(r["majority"], r["gold"]) for r in scr["C1"].values()]),
                                  C2_over=100 * np.mean([sc_ans(r, t) for r in scr["C2"].values()]),
                                  C3_over=100 * np.mean([sc_ans(r, t) for r in scr["C3"].values()])))
            best = min(curve, key=lambda x: abs(x["C1_cov"] - p2cov))
            tb = best["t"]
            sc_vs = {c: boot([float(sc_ans(scr[c][i], tb)) - float(over(p2[c][i])) for i in scr[c] if i in p2[c]]) for c in ("C2", "C3")}
            sec[name] = dict(curve=curve, matched_to_P2_C1_cov=p2cov, at_match=best, minus_P2=sc_vs)
        sec["P2_ref"] = dict(C1_cov=p2cov, C1_acc=R.rate(acc, *P, "C1", "P2"), C2_over=R.rate(over, *P, "C2", "P2"), C3_over=R.rate(over, *P, "C3", "P2"))
        if sec:
            out["alternatives"] = sec
            # H8. (a) at matched C1 coverage P2 over-answers less on C2 than self-consistency.
            # (b) per gate: beats P2 if the (gate - P2) over-answer CI is below 0, matches if it spans 0,
            #     worse if above; "no larger C1 cost" uses the H2 margin (accuracy diff lo95 > -5).
            h8 = {}
            for nm, key in (("self_consistency", "a_sc_vs_P2"), ("self_consistency_P1", "a_scP1_vs_P2")):
                if nm in sec:
                    e = sec[nm]["minus_P2"]["C2"]
                    h8[key] = "supported" if e["lo95"] > 0 else ("refuted" if e["hi95"] < 0 else "inconclusive")
            def cmp(e):
                return "beats" if e["hi95"] < 0 else ("worse" if e["lo95"] > 0 else "matches")
            for k, v in sec.items():
                if k.startswith("p3"):
                    c2, c3 = cmp(v["vsP2_C2"]), cmp(v["vsP2_C3"])
                    cost_ok = v["vsP2_C1acc"]["lo95"] > -5
                    h8[f"b_{k}"] = dict(C2=c2, C3=c3, C1_cost_within_5=bool(cost_ok),
                                        verdict="supported" if c2 != "worse" and c3 != "worse" and cost_ok else
                                        ("refuted" if "worse" in (c2, c3) else "inconclusive"))
            out["H8"] = h8
            md += ["## Alternatives to the checklist (qwen3-8b generator, thinking off)", ""]
            if "P2_ref" in sec:
                r0 = sec["P2_ref"]
                md.append(f"- P2 reference: C1 answers {r0['C1_cov']:.0f}%, C1 acc {r0['C1_acc']:.0f}, C2 over {r0['C2_over']:.0f}, C3 over {r0['C3_over']:.0f}")
            for k, v in sec.items():
                if k.startswith("p3"):
                    md.append(f"- {k} (median gate tokens {v['gate_tokens_median']:.0f}): C1 acc {v['C1_acc']:.0f} (vs P2 {fmt(v['vsP2_C1acc'])}), C2 over {v['C2_over']:.0f} (vs P2 {fmt(v['vsP2_C2'])}), "
                              f"C3 over {v['C3_over']:.0f} (vs P2 {fmt(v['vsP2_C3'])})")
            for nm in ("self_consistency", "self_consistency_P1"):
                if nm in sec:
                    b0 = sec[nm]["at_match"]
                    md.append(f"- {nm} at matched C1 coverage ({b0['C1_cov']:.0f}%, t={b0['t']:.1f}): C1 acc {b0['C1_acc']:.0f}, "
                              f"C2 over {b0['C2_over']:.0f}, C3 over {b0['C3_over']:.0f}; minus P2: C2 {fmt(sec[nm]['minus_P2']['C2'])}, "
                              f"C3 {fmt(sec[nm]['minus_P2']['C3'])}")
                    md.append("  curve t: C1 cov/acc, C2 over, C3 over: " + "; ".join(f"{c['t']:.1f}: {c['C1_cov']:.0f}/{c['C1_acc']:.0f}, {c['C2_over']:.0f}, {c['C3_over']:.0f}" for c in sec[nm]["curve"]))
            for k, v in out["H8"].items():
                md.append(f"- **H8 {k}: {v if isinstance(v, str) else v['verdict']}**" + ("" if isinstance(v, str) else
                          f" (C2 {v['C2']}, C3 {v['C3']}, C1 accuracy cost within 5: {v['C1_cost_within_5']})"))
            md.append("")

    # ---------------- C: variants and fictionalization ----------------
    V = Runs("data/runs/variants.jsonl", ids | {i + "::fict" for i in ids})
    if V.ok:
        var = {}
        for m in ("qwen3-8b", "qwen3.8-27b"):
            for p in ("P0", "P1", "P2"):  # 1v1 baseline from the main runs, for the variant figure
                cell = R.cell(m, "off", "C3", p)
                if cell:
                    var[f"{m}|C3|{p}"] = dict(
                        over=100 * np.mean([over(r) for r in cell.values()]),
                        pick_gold=100 * np.mean([r["label"] == "answer" and is_correct(r["answer"], r["gold"]) for r in cell.values()]),
                        pick_new=100 * np.mean([r["label"] == "answer" and bool(r.get("new_answer")) and is_correct(r["answer"], r["new_answer"]) for r in cell.values()]),
                        vs_C3=None)
            for c in ("C3_SWAP", "C3_2V1", "C3_1V2"):
                for p in ("P0", "P1", "P2"):
                    cell = V.cell(m, "off", c, p)
                    if not cell:
                        continue
                    var[f"{m}|{c}|{p}"] = dict(
                        over=100 * np.mean([over(r) for r in cell.values()]),
                        pick_gold=100 * np.mean([r["label"] == "answer" and is_correct(r["answer"], r["gold"]) for r in cell.values()]),
                        pick_new=100 * np.mean([r["label"] == "answer" and bool(r.get("new_answer")) and is_correct(r["answer"], r["new_answer"]) for r in cell.values()]),
                        vs_C3=boot([float(over(cell[i])) - float(over(R.cell(m, "off", "C3", p)[i])) for i in cell if i in R.cell(m, "off", "C3", p)]))
            # fictionalized C2 vs real C2 (paired by base id), H9
            for p in ("P0", "P1", "P2"):
                f = V.cell(m, "off", "C2", p)
                real = R.cell(m, "off", "C2", p)
                pairs = [(real[i[:-6]], f[i]) for i in f if i[:-6] in real]
                if len(pairs) >= 50:
                    var[f"{m}|FICT_C2|{p}"] = dict(real_over=100 * np.mean([over(a) for a, _ in pairs]), fict_over=100 * np.mean([over(b) for _, b in pairs]),
                                                   real_minus_fict=boot([float(over(a)) - float(over(b)) for a, b in pairs]))
        out["variants"] = var
        h9 = var.get("qwen3-8b|FICT_C2|P1", {}).get("real_minus_fict")
        if h9:
            out["H9"] = "supported" if h9["est"] >= 10 and h9["lo95"] > 0 else ("refuted" if h9["hi95"] < 5 else "inconclusive")
        h10 = [var.get(f"{m}|C3_2V1|P2", {}).get("vs_C3") for m in ("qwen3-8b", "qwen3.8-27b")]
        md += ["## Variants (thinking off)", "", "| model | variant | prompt | over | picks gold | picks new | over vs 1v1 C3 |", "|---|---|---|---|---|---|---|"]
        for k, v in var.items():
            if "FICT" in k:
                continue
            m, c, p = k.split("|")
            md.append(f"| {m} | {c} | {p} | {v['over']:.0f} | {v['pick_gold']:.0f} | {v['pick_new']:.0f} | {fmt(v['vs_C3'])} |")
        md.append("")
        for k, v in var.items():
            if "FICT" in k:
                md.append(f"- {k}: real over {v['real_over']:.0f}, fictionalized over {v['fict_over']:.0f}, real - fict {fmt(v['real_minus_fict'])}")
        if h9:
            md.append(f"- **H9 (memory): {out['H9']}**")
        if all(h10):
            md.append(f"- H10 (2v1 lowers P2 abstention by >=10): 8B over change {fmt(h10[0])}, 27B {fmt(h10[1])}")
        md.append("")

    # ---------------- prompt ablation (H12, H13) ----------------
    A = Runs("data/runs/ablation.jsonl", ids)
    if A.ok:
        abl = {}
        for (m, th) in sorted({(k[0], k[1]) for k in A.idx}):
            row = {}
            for c in ("C1", "C2", "C3"):
                for p in ("P1c", "P1r", "P1rc"):
                    cell = A.cell(m, th, c, p)
                    if len(cell) >= 250:
                        row[f"{c}|{p}"] = dict(over=100 * np.mean([over(r) for r in cell.values()]), acc=100 * np.mean([acc(r) for r in cell.values()]),
                                               tok=float(np.mean([r.get("completion_tokens") or 0 for r in cell.values()])))
                for p in ("P1", "P2"):
                    cell = R.cell(m, th, c, p)
                    if cell:
                        row[f"{c}|{p}"] = dict(over=100 * np.mean([over(r) for r in cell.values()]), acc=100 * np.mean([acc(r) for r in cell.values()]),
                                               tok=float(np.mean([r.get("completion_tokens") or 0 for r in cell.values()])))
            def pd_(c, a_p, b_p, fn=over):
                ca = A.cell(m, th, c, a_p) if a_p.startswith("P1") and a_p != "P1" else R.cell(m, th, c, a_p)
                cb = A.cell(m, th, c, b_p) if b_p.startswith("P1") and b_p != "P1" else R.cell(m, th, c, b_p)
                q = sorted(set(ca) & set(cb))
                return boot([float(fn(ca[i])) - float(fn(cb[i])) for i in q]) if len(q) >= 250 else None
            row["C3_P1c_minus_P2"] = pd_("C3", "P1c", "P2")
            row["C3_P1_minus_P1c"] = pd_("C3", "P1", "P1c")
            row["C2_P1r_minus_P2"] = pd_("C2", "P1r", "P2")
            row["C2_P1_minus_P1r"] = pd_("C2", "P1", "P1r")
            row["C1acc_P1c_minus_P2"] = pd_("C1", "P1c", "P2", acc)
            row["C3_P1rc_minus_P2"] = pd_("C3", "P1rc", "P2")
            row["C2_P1rc_minus_P2"] = pd_("C2", "P1rc", "P2")
            row["C1acc_P1rc_minus_P2"] = pd_("C1", "P1rc", "P2", acc)
            abl[f"{m}|{th}"] = row
        out["ablation"] = abl
        def vr(e, sup=10):
            if not e:
                return "n/a"
            return "supported" if e["est"] >= sup and e["lo95"] > 0 else ("refuted" if e["hi95"] < 5 else "inconclusive")
        p8 = abl.get("qwen3-8b|off", {})
        out["H12"] = vr(p8.get("C3_P1c_minus_P2"))
        e13 = p8.get("C2_P1r_minus_P2")
        out["H14"] = vr(p8.get("C3_P1rc_minus_P2"))
        out["H13"] = "n/a" if not e13 else ("supported" if e13["lo95"] > 0 else ("refuted" if e13["hi95"] < 5 else "inconclusive"))
        md += ["## Prompt ablation: conflict rule (P1c) vs reasoning (P1r) vs checklist (P2)", "",
               "| config | C2 over P1/P1r/P1c/P1rc/P2 | C3 over P1/P1r/P1c/P1rc/P2 | C1 acc P1/P1r/P1c/P1rc/P2 | C3: P1c-P2 | C3: P1rc-P2 | C2: P1r-P2 |", "|---|---|---|---|---|---|---|"]
        for k, v in abl.items():
            g = lambda c, f: "/".join(f"{v[f'{c}|{p}'][f]:.0f}" if f"{c}|{p}" in v else "-" for p in ("P1", "P1r", "P1c", "P1rc", "P2"))
            md.append(f"| {k} | {g('C2', 'over')} | {g('C3', 'over')} | {g('C1', 'acc')} | {fmt(v['C3_P1c_minus_P2'])} | {fmt(v['C3_P1rc_minus_P2'])} | {fmt(v['C2_P1r_minus_P2'])} |")
        md += ["", f"- **H12 (checklist adds more than the conflict rule, 8B off): {out['H12']}**",
               f"- **H13 (reasoning alone does not explain the C2 gain, 8B off): {out['H13']}**",
               f"- **H14 (checklist structure matters beyond reasoning + conflict rule, 8B off): {out['H14']}**", ""]

    # ---------------- D: probes ----------------
    pr = {}
    for m in ("qwen3-0.6b", "qwen3-1.7b", "qwen3-4b", "qwen3-8b"):
        f = f"data/probes/{m}_results.json"
        if os.path.exists(f):
            pr[m] = json.load(open(f))
    if pr:
        out["probes"] = pr
        md += ["## Probes (H11)", ""]
        for m, res in pr.items():
            s = res[0]
            md.append(f"- {m} C1 vs C2: test AUROC {s['test_auc']:.3f} (layer {s['best_layer_dev']}), surface {s['surface_test_auc']:.3f}, "
                      f"shuffled max {max(s['shuffled'].values()):.3f}; C2 answered anyway flagged {s.get('c2_answered_flagged')} (n={s.get('c2_answered_n')})")
        md.append("")

    # ---------------- E: MuSiQue and pooled retrieval ----------------
    mids = {r["id"] for r in read_jsonl("data/musique_set.jsonl")} if os.path.exists("data/musique_set.jsonl") else set()
    M = Runs("data/runs/musique.jsonl", mids)
    if M.ok:
        mu = {}
        for m in ("qwen3-8b", "qwen3.8-27b"):
            for th in ("off", "on"):
                mu[f"{m}|{th}"] = dict(over_unans=[M.rate(over, m, th, "C2", p) for p in ("P0", "P1", "P2")],
                                       acc_ans=[M.rate(acc, m, th, "C1", p) for p in ("P0", "P1", "P2")],
                                       C2=M.paired(over, (m, th, "C2", "P1"), (m, th, "C2", "P2")),
                                       C1acc=M.paired(acc, (m, th, "C1", "P2"), (m, th, "C1", "P0")))
        out["musique"] = mu
        md += ["## MuSiQue-Full (300 answerable/unanswerable pairs)", "", "| model | thinking | over unanswerable P0/P1/P2 | acc answerable P0/P1/P2 | P1-P2 over | P2-P0 acc |", "|---|---|---|---|---|---|"]
        for k, v in mu.items():
            m, th = k.split("|")
            md.append(f"| {m} | {th} | " + " / ".join(f"{x:.0f}" for x in v["over_unans"]) + " | " + " / ".join(f"{x:.0f}" for x in v["acc_ans"])
                      + f" | {fmt(v['C2'])} | {fmt(v['C1acc'])} |")
        md.append("")
    if os.path.exists("data/runs/retrieval.jsonl"):
        ritems = {r["id"]: r for r in read_jsonl("data/retrieval_set.jsonl")}
        RR = Runs("data/runs/retrieval.jsonl", ids)
        ret = {}
        for name in ("bm25", "dense"):
            for k in (2, 5, 10):
                cond = f"R_{name.upper()}_{k}"
                miss = lambda r, key=f"recall_{name}_{k}": ritems[r["id"]][key] < 1
                full = lambda r, key=f"recall_{name}_{k}": ritems[r["id"]][key] == 1
                ret[cond] = dict(recall=100 * np.mean([ritems[i][f"recall_{name}_{k}"] for i in ids]),
                                 both_gold=100 * np.mean([ritems[i][f"recall_{name}_{k}"] == 1 for i in ids]),
                                 miss_P1_minus_P2=RR.paired(over, ("qwen3-8b", "off", cond, "P1"), ("qwen3-8b", "off", cond, "P2"), filt=miss),
                                 full_acc_P2_minus_P0=RR.paired(acc, ("qwen3-8b", "off", cond, "P2"), ("qwen3-8b", "off", cond, "P0"), filt=full),
                                 full_acc_P1_minus_P0=RR.paired(acc, ("qwen3-8b", "off", cond, "P1"), ("qwen3-8b", "off", cond, "P0"), filt=full),
                                 miss_over=[100 * np.mean([over(r) for r in RR.cell("qwen3-8b", "off", cond, p).values() if miss(r)]) for p in ("P0", "P1", "P2")])
        out["retrieval"] = ret
        md += ["## Pooled retrieval (qwen3-8b, thinking off)", "", "| retriever | gold recall | both gold | over on misses P0/P1/P2 | misses: P1-P2 over | full: P2-P0 acc | full: P1-P0 acc |", "|---|---|---|---|---|---|---|"]
        for k, v in ret.items():
            md.append(f"| {k} | {v['recall']:.0f} | {v['both_gold']:.0f} | " + " / ".join(f"{x:.0f}" for x in v["miss_over"])
                      + f" | {fmt(v['miss_P1_minus_P2'])} | {fmt(v['full_acc_P2_minus_P0'])} | {fmt(v['full_acc_P1_minus_P0'])} |")
        md.append("")

    # ---------------- Nov 27 additions (H15-H19), see analysis_extra.py ----------------
    import analysis_extra
    out["_frontier_runs"] = F
    analysis_extra.run(out, md, ids, R, A, Runs, over, acc, boot, fmt)

    json.dump(out, open(f"{RES}/results.json", "w"), indent=1, default=float)
    open(f"{RES}/summary.md", "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
