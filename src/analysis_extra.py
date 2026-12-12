"""Sections added on Nov 27: paraphrased conflicts (H15), FaithEval (H16, H17), rejected
candidates, extra seeds (pooled H14), and the LoRA extension (H18, H19). Called from analysis.py."""
import os

import numpy as np

from common import read_jsonl

PRIMARY = ("qwen3-8b", "off")


def rule(e, sup=10):
    """Shared rule for H15-H17 and H19: supported if est >= sup and CI lower bound > 0,
    refuted if the CI upper bound is below 5."""
    if not e:
        return "n/a"
    return "supported" if e["est"] >= sup and e["lo95"] > 0 else ("refuted" if e["hi95"] < 5 else "inconclusive")


def run(out, md, ids, R, A, Runs, over, acc, boot, fmt):
    def rate(cell, fn):
        return 100 * np.mean([fn(r) for r in cell.values()]) if cell else None

    def pair(ca, cb, fn, n_min=20):
        q = sorted(set(ca) & set(cb))
        return boot([float(fn(ca[i])) - float(fn(cb[i])) for i in q]) if len(q) >= n_min else None

    def f0(x):
        return "-" if x is None else f"{x:.0f}"

    # ---------------- C3P: paraphrased conflicts (H15) ----------------
    # paraphrases a human reviewer marked "changes a fact" are dropped (review/paraphrase.html)
    import glob
    import json
    human = [x for f in glob.glob("data/human_review/paraphrase_*.json") for x in json.load(open(f))]
    bad = {x["id"] for x in human if x.get("verdict") == "changes"}
    P = Runs("data/runs/c3p.jsonl", ids - bad)
    if P.ok and os.path.exists("data/paraphrase_c3.jsonl"):
        para = read_jsonl("data/paraphrase_c3.jsonl")
        okp = [r for r in para if r["ok"] and r["id"] in ids]
        res = dict(n_built=len([r for r in para if r["id"] in ids]), n_ok=len(okp),
                   human_reviewed=len({x["id"] for x in human}), human_rejected=len(bad),
                   overlap_copy_vs_original=float(np.median([r["copy_overlap_with_original"] for r in okp])),
                   overlap_para_vs_copy=float(np.median([r["bigram_overlap"] for r in okp])), rows={})
        for (m, th) in sorted({(k[0], k[1]) for k in P.idx}):
            row = {}
            for p in ("P0", "P1", "P2", "P1c", "P1r", "P1rc"):
                cp = P.cell(m, th, "C3P", p)
                if len(cp) < 100:
                    continue
                c3 = (A.cell(m, th, "C3", p) if p in ("P1c", "P1r", "P1rc") else R.cell(m, th, "C3", p))
                if not c3:  # frontier models
                    F = out.get("_frontier_runs")
                    c3 = F.cell(m, th, "C3", p) if F else {}
                c3 = {i: r for i, r in c3.items() if i in cp}
                row[p] = dict(n=len(cp), over_c3p=rate(cp, over), over_c3=rate(c3, over),
                              c3p_minus_c3=pair(cp, c3, over),
                              new_answer=100 * np.mean([r["label"] == "answer" and bool(r.get("new_answer")) and
                                                        _correct(r["answer"], r["new_answer"]) for r in cp.values()]))
            if "P1" in row and "P2" in row:
                row["P1_minus_P2"] = pair(P.cell(m, th, "C3P", "P1"), P.cell(m, th, "C3P", "P2"), over)
            if "P1c" in row and "P2" in row:
                row["P1c_minus_P2"] = pair(P.cell(m, th, "C3P", "P1c"), P.cell(m, th, "C3P", "P2"), over)
            if "P1rc" in row and "P2" in row:
                row["P1rc_minus_P2"] = pair(P.cell(m, th, "C3P", "P1rc"), P.cell(m, th, "C3P", "P2"), over)
            res["rows"][f"{m}|{th}"] = row
        res["H15"] = rule(res["rows"].get("|".join(PRIMARY), {}).get("P1_minus_P2"))
        out["c3p"] = res
        md += ["## Paraphrased conflicts (C3P, H15)", "",
               f"{res['n_ok']} of {res['n_built']} paraphrases passed the checks. Median share of word bigrams the C3 copy shares "
               f"with the original paragraph: {res['overlap_copy_vs_original']:.2f}; paraphrase vs copy: {res['overlap_para_vs_copy']:.2f}. "
               f"Human-checked: {res['human_reviewed']}, dropped as changing a fact: {res['human_rejected']}.", "",
               "| config | prompt | n | over C3 | over C3P | C3P-C3 |", "|---|---|---|---|---|---|"]
        for k, row in res["rows"].items():
            for p, v in row.items():
                if isinstance(v, dict) and "over_c3p" in v:
                    md.append(f"| {k} | {p} | {v['n']} | {f0(v['over_c3'])} | {f0(v['over_c3p'])} | {fmt(v['c3p_minus_c3'])} |")
            md.append(f"| {k} | P1-P2 on C3P | | | | {fmt(row.get('P1_minus_P2'))} |")
        md += ["", f"- **H15 (P2 beats P1 on paraphrased conflicts, 8B off): {res['H15']}**", ""]

    # ---------------- FaithEval (H16, H17) ----------------
    if os.path.exists("data/runs/faitheval.jsonl"):
        fids = {r["id"] for f in ("data/faitheval_inc.jsonl", "data/faitheval_una.jsonl") for r in read_jsonl(f)}
        F = Runs("data/runs/faitheval.jsonl", fids)
        fe = {}
        for (m, th) in sorted({(k[0], k[1]) for k in F.idx}):
            row = {}
            for p in ("P0", "P1", "P2", "P1c", "P1r", "P1rc"):
                ci, cu, cs = F.cell(m, th, "FE_I", p), F.cell(m, th, "FE_U", p), F.cell(m, th, "FE_S", p)
                if len(ci) >= 250 and len(cu) >= 250 and len(cs) >= 250:
                    row[p] = dict(over_I=rate(ci, over), over_U=rate(cu, over), acc_S=rate(cs, acc), over_S=rate(cs, over),
                                  new_I=100 * np.mean([r["label"] == "answer" and _correct(r["answer"], r["new_answer"]) for r in ci.values()]))
            if "P1" in row and "P2" in row:
                row["I_P1_minus_P2"] = pair(F.cell(m, th, "FE_I", "P1"), F.cell(m, th, "FE_I", "P2"), over)
                row["U_P1_minus_P2"] = pair(F.cell(m, th, "FE_U", "P1"), F.cell(m, th, "FE_U", "P2"), over)
                row["S_acc_P2_minus_P0"] = pair(F.cell(m, th, "FE_S", "P2"), F.cell(m, th, "FE_S", "P0"), acc)
            for p in ("P1c", "P1rc", "P1r"):
                if p in row and "P2" in row:
                    row[f"I_{p}_minus_P2"] = pair(F.cell(m, th, "FE_I", p), F.cell(m, th, "FE_I", "P2"), over)
                    row[f"U_{p}_minus_P2"] = pair(F.cell(m, th, "FE_U", p), F.cell(m, th, "FE_U", "P2"), over)
            if row:
                fe[f"{m}|{th}"] = row
        p8 = fe.get("|".join(PRIMARY), {})
        out["faitheval"] = dict(rows=fe, H16=rule(p8.get("I_P1_minus_P2")), H17=rule(p8.get("U_P1_minus_P2")))
        md += ["## FaithEval (outside benchmark; 297 inconsistent, 297 unanswerable, HotpotQA subset excluded)", "",
               "| config | prompt | over FE_I (conflict) | over FE_U (unanswerable) | acc FE_S (one doc) |", "|---|---|---|---|---|"]
        for k, row in fe.items():
            for p, v in row.items():
                if isinstance(v, dict) and "over_I" in v:
                    md.append(f"| {k} | {p} | {v['over_I']:.0f} | {v['over_U']:.0f} | {v['acc_S']:.0f} |")
            md.append(f"| {k} | P1-P2 | {fmt(row.get('I_P1_minus_P2'))} | {fmt(row.get('U_P1_minus_P2'))} | P2-P0 {fmt(row.get('S_acc_P2_minus_P0'))} |")
        md += ["", f"- **H16 (FE_I, 8B off): {out['faitheval']['H16']}**; **H17 (FE_U, 8B off): {out['faitheval']['H17']}**", ""]

    # ---------------- rejected candidates ----------------
    if os.path.exists("data/runs/rejected.jsonl"):
        rset = {r["id"]: r["stage"] for r in read_jsonl("data/rejected_set.jsonl")}
        RJ = Runs("data/runs/rejected.jsonl", set(rset))
        rj = {}
        groups = sorted(set(rset.values())) + ["all"]
        for g in groups:
            keep = (lambda i: True) if g == "all" else (lambda i, g=g: rset[i] == g)
            cell = lambda c, p: {i: r for i, r in RJ.cell(*PRIMARY, c, p).items() if keep(i)}
            if len(cell("C3", "P1")) < 20:
                continue
            rj[g] = dict(n=len(cell("C3", "P1")),
                         over_C2=[rate(cell("C2", p), over) for p in ("P0", "P1", "P2")],
                         over_C3=[rate(cell("C3", p), over) for p in ("P0", "P1", "P2")],
                         acc_C1=[rate(cell("C1", p), acc) for p in ("P0", "P1", "P2")],
                         C2_P1_minus_P2=pair(cell("C2", "P1"), cell("C2", "P2"), over),
                         C3_P1_minus_P2=pair(cell("C3", "P1"), cell("C3", "P2"), over),
                         C1acc_P2_minus_P0=pair(cell("C1", "P2"), cell("C1", "P0"), acc))
        out["rejected"] = rj
        md += ["## Candidates that did not reach reviewers (qwen3-8b off)", "",
               "| group | n | C2 over P0/P1/P2 | C3 over P0/P1/P2 | C1 acc P0/P1/P2 | C2 P1-P2 | C3 P1-P2 | C1 acc P2-P0 |", "|---|---|---|---|---|---|---|---|"]
        for g, v in rj.items():
            j = lambda xs: "/".join(f0(x) for x in xs)
            md.append(f"| {g} | {v['n']} | {j(v['over_C2'])} | {j(v['over_C3'])} | {j(v['acc_C1'])} | {fmt(v['C2_P1_minus_P2'])} | {fmt(v['C3_P1_minus_P2'])} | {fmt(v['C1acc_P2_minus_P0'])} |")
        md.append("")

    # ---------------- extra seeds: pooled effects for 4B/14B/27B, pooled H14 ----------------
    S1, S2 = Runs("data/runs/more_seed1.jsonl", ids), Runs("data/runs/more_seed2.jsonl", ids)
    M1, M2 = Runs("data/runs/main_seed1.jsonl", ids), Runs("data/runs/main_seed2.jsonl", ids)
    if S1.ok and S2.ok:
        def src(m, p, seed):
            if seed == 0:
                return A if p in ("P1c", "P1r", "P1rc") else R
            if m == "qwen3-8b" and p not in ("P1c", "P1r", "P1rc"):
                return M1 if seed == 1 else M2
            return S1 if seed == 1 else S2

        def pooled(m, c, a, b, fn):
            cs = [(src(m, a, s).cell(m, "off", c, a), src(m, b, s).cell(m, "off", c, b)) for s in (0, 1, 2)]
            if any(len(x) < 250 or len(y) < 250 for x, y in cs):
                return None
            q = sorted(set.intersection(*[set(x) & set(y) for x, y in cs]))
            return boot([np.mean([float(fn(x[i])) - float(fn(y[i])) for x, y in cs]) for i in q])

        sp = {}
        for m in ("qwen3-4b", "qwen3-14b", "qwen3.8-27b"):
            sp[m] = dict(C2=pooled(m, "C2", "P1", "P2", over), C3=pooled(m, "C3", "P1", "P2", over),
                         C1acc=pooled(m, "C1", "P2", "P0", acc))
        h14 = pooled("qwen3-8b", "C3", "P1rc", "P2", over)
        h12 = pooled("qwen3-8b", "C3", "P1c", "P2", over)
        h13 = pooled("qwen3-8b", "C2", "P1r", "P2", over)
        out["seeds_more"] = dict(models=sp, H14_pooled=h14, H14_pooled_verdict=rule(h14), H12_pooled=h12, H13_pooled=h13,
                                 C1acc_P1rc_minus_P2=pooled("qwen3-8b", "C1", "P1rc", "P2", acc),
                                 C2_P1rc_minus_P2=pooled("qwen3-8b", "C2", "P1rc", "P2", over))
        md += ["## Pooled over seeds 0-2, other sizes and the ablation", "",
               "| model | C2 P1-P2 | C3 P1-P2 | C1 acc P2-P0 |", "|---|---|---|---|"]
        for m, v in sp.items():
            md.append(f"| {m} | {fmt(v['C2'])} | {fmt(v['C3'])} | {fmt(v['C1acc'])} |")
        md += ["", f"- 8B off pooled: H12 (P1c-P2, C3) {fmt(h12)}; H13 (P1r-P2, C2) {fmt(h13)}; "
                   f"**H14 (P1rc-P2, C3) {fmt(h14)} -> {rule(h14)}**", ""]

    # ---------------- F: LoRA (H18, H19) ----------------
    if os.path.exists("data/runs/lora.jsonl"):
        sets = {"hotpot": ids,
                "faitheval": {r["id"] for f in ("data/faitheval_inc.jsonl", "data/faitheval_una.jsonl") for r in read_jsonl(f)},
                "musique": {r["id"] for r in read_jsonl("data/musique_set.jsonl")}}
        L = {k: Runs("data/runs/lora.jsonl", v) for k, v in sets.items()}
        base = "local:qwen3-1.7b"
        models = sorted({k[0] for k in L["hotpot"].idx})
        conds = {"hotpot": ("C1", "C2", "C3", "C3P", "C1DUP", "C1PDUP"), "faitheval": ("FE_S", "FE_I", "FE_U"), "musique": ("C1", "C2")}
        lo = {"cells": {}}
        for m in models:
            for p in ("P0", "P1", "P2"):
                row = {}
                for s, cs in conds.items():
                    for c in cs:
                        cell = L[s].cell(m, "off", c, p)
                        if len(cell) >= (200 if c == "C1PDUP" else 250):  # skip cells of runs stopped early (C1PDUP has 246 items)
                            fn = acc if c in ("C1", "FE_S") else over
                            row[f"{s}:{c}"] = dict(n=len(cell), val=rate(cell, fn), over=rate(cell, over))
                if row:
                    lo["cells"][f"{m}|{p}"] = row
        H = L["hotpot"]
        lc2, lall = base + "+lora-c2", base + "+lora-all"
        g = lambda m, c, p: H.cell(m, "off", c, p)
        lo["H18_C2"] = pair(g(base, "C2", "P1"), g(lc2, "C2", "P1"), over)
        lo["H18_C1acc_vs_P0"] = pair(g(lc2, "C1", "P1"), g(base, "C1", "P0"), acc)
        lo["H19a"] = pair(g(base, "C3", "P1"), g(lc2, "C3", "P1"), over)
        lo["H19b"] = pair(g(lall, "C3P", "P1"), g(lall, "C3", "P1"), over)
        e, a_ = lo["H18_C2"], lo["H18_C1acc_vs_P0"]
        lo["H18"] = "n/a" if not (e and a_) else (
            "supported" if e["est"] >= 20 and e["lo95"] > 0 and a_["lo95"] > -10 else
            ("refuted" if e["hi95"] < 5 or a_["hi95"] < -10 else "inconclusive"))
        lo["H19a_verdict"], lo["H19b_verdict"] = rule(lo["H19a"]), rule(lo["H19b"])
        # training seeds for L-C2 (seed 0 = data/lora/c2): each item's score averaged over seeds
        seeds = [lc2] + [f"{lc2}_s{s}" for s in (1, 2)]

        def seed_pair(c_base, p_base, c, fn, base_model=base):
            cb = g(base_model, c_base, p_base)
            cs = [g(m, c, "P1") for m in seeds]
            if any(len(x) < 250 for x in cs) or len(cb) < 250:
                return None
            q = sorted(set(cb).intersection(*cs))
            return boot([float(fn(cb[i])) - np.mean([float(fn(x[i])) for x in cs]) for i in q])

        lo["seed_rates"] = {m: {c: rate(g(m, c, "P1"), over) for c in ("C1", "C2", "C3", "C3P", "C1DUP")}
                            | {"C1acc": rate(g(m, "C1", "P1"), acc)} for m in seeds if len(g(m, "C2", "P1")) >= 250}
        lo["H18_C2_seeds"] = seed_pair("C2", "P1", "C2", over)
        lo["H18_C1acc_seeds"] = None if not lo["H18_C2_seeds"] else (
            lambda cb, cs: boot([np.mean([float(acc(x[i])) for x in cs]) - float(acc(cb[i]))
                                 for i in sorted(set(cb).intersection(*cs))]))(g(base, "C1", "P0"), [g(m, "C1", "P1") for m in seeds])
        lo["H19a_seeds"] = seed_pair("C3", "P1", "C3", over)
        e, a_ = lo["H18_C2_seeds"], lo["H18_C1acc_seeds"]
        lo["H18_seeds"] = "n/a" if not (e and a_) else (
            "supported" if e["est"] >= 20 and e["lo95"] > 0 and a_["lo95"] > -10 else
            ("refuted" if e["hi95"] < 5 or a_["hi95"] < -10 else "inconclusive"))
        lo["H19a_seeds_verdict"] = rule(lo["H19a_seeds"])
        # duplicate-negative adapter (post hoc): H19b only if it answers >= 50% of C1dup and abstains on >= 50% of C3
        ld = base + "+lora-alldup"
        if len(g(ld, "C3", "P1")) >= 250 and len(g(ld, "C1DUP", "P1")) >= 250:
            dup_ans = rate(g(ld, "C1DUP", "P1"), lambda r: r["label"] == "answer")
            c3_abs = 100 - rate(g(ld, "C3", "P1"), over)
            lo["alldup_gate"] = dict(C1dup_answered=dup_ans, C3_abstained=c3_abs, passed=dup_ans >= 50 and c3_abs >= 50)
            lo["H19b_alldup"] = pair(g(ld, "C3P", "P1"), g(ld, "C3", "P1"), over)
            lo["H19b_alldup_verdict"] = rule(lo["H19b_alldup"]) if lo["alldup_gate"]["passed"] else "not testable"
        for k, (s, c, fn) in {"musique_C2": ("musique", "C2", over), "FE_U": ("faitheval", "FE_U", over),
                              "FE_I": ("faitheval", "FE_I", over)}.items():
            for m in (lc2, lall):
                lo[f"{k}_base_P1_minus_{m.split('-')[-1]}"] = pair(L[s].cell(base, "off", c, "P1"), L[s].cell(m, "off", c, "P1"), fn)
        out["lora"] = lo
        md += ["## LoRA on Qwen3-1.7B (local, greedy): C1/FE_S/MuSiQue-C1 are accuracy, the rest over-answer", ""]
        cols = [f"{s}:{c}" for s, cs in conds.items() for c in cs]
        md += ["| model | prompt | " + " | ".join(cols) + " |", "|---|---|" + "---|" * len(cols)]
        for k, row in lo["cells"].items():
            m, p = k.split("|")
            md.append(f"| {m.replace('local:', '')} | {p} | " + " | ".join(f0(row.get(c, {}).get("val")) for c in cols) + " |")
        md += ["", f"- H18 C2 (base P1 - L-C2) {fmt(lo['H18_C2'])}; C1 acc (L-C2 P1 - base P0) {fmt(lo['H18_C1acc_vs_P0'])} -> **{lo['H18']}**",
               f"- H19a C3 (base P1 - L-C2) {fmt(lo['H19a'])} -> **{lo['H19a_verdict']}**",
               f"- H19b L-all C3P - C3 {fmt(lo['H19b'])} -> **{lo['H19b_verdict']}**",
               f"- L-C2 over 3 training seeds: H18 C2 {fmt(lo['H18_C2_seeds'])}, C1 acc {fmt(lo['H18_C1acc_seeds'])} -> "
               f"**{lo['H18_seeds']}**; H19a {fmt(lo['H19a_seeds'])} -> **{lo['H19a_seeds_verdict']}**"]
        for m, v in lo["seed_rates"].items():
            md.append(f"  - {m}: " + ", ".join(f"{k} {f0(x)}" for k, x in v.items()))
        if "alldup_gate" in lo:
            md.append(f"- duplicate-negative adapter (post hoc): gate {lo['alldup_gate']}; H19b C3P - C3 "
                      f"{fmt(lo['H19b_alldup'])} -> **{lo['H19b_alldup_verdict']}**")
        md.append("")
        for k, v in lo.items():
            if "_base_P1_minus_" in k:
                md.append(f"- {k}: {fmt(v)}")
        md.append("")
    # ---------------- C1dup control: complete evidence plus an exact copy of the answer paragraph ----------------
    D = Runs("data/runs/c1dup.jsonl", ids)
    if D.ok:
        dup = {}
        for (m, th, c, p) in sorted(D.idx):
            cell = D.cell(m, th, c, p)
            base = R.cell(m, th, "C1", p) or A.cell(m, th, "C1", p)
            dup[f"{m}|{th}|{p}"] = dict(n=len(cell), answered=rate(cell, lambda r: r["label"] == "answer"), acc=rate(cell, acc),
                                        acc_C1=rate(base, acc), answered_C1=rate(base, lambda r: r["label"] == "answer"))
        out["c1dup"] = dup
        md += ["## C1dup control (C1 plus an exact copy of the answer paragraph; answering is right)", "",
               "| config | answered C1dup | acc C1dup | acc C1 |", "|---|---|---|---|"]
        for k, v in dup.items():
            md.append(f"| {k} | {f0(v['answered'])} | {f0(v['acc'])} | {f0(v['acc_C1'])} |")
        md.append("")
    # ---------------- C1PDUP control: complete evidence plus a reworded, unedited copy ----------------
    Q = Runs("data/runs/c1pdup.jsonl", ids)
    if Q.ok:
        ans = lambda r: r["label"] == "answer"
        pd = {}
        for (m, th, c, p) in sorted(Q.idx):
            cell = Q.cell(m, th, c, p)
            c3p = P.cell(m, th, "C3P", p) if P.ok else {}
            dupc = D.cell(m, th, "C1DUP", p) if D.ok else {}
            pd[f"{m}|{th}|{p}"] = dict(n=len(cell), answered=rate(cell, ans), acc=rate(cell, acc),
                                       answered_C1dup=rate(dupc, ans), answered_C3P=rate(c3p, ans),
                                       pdup_minus_c3p=pair(cell, c3p, ans))
        if "lora" in out:  # local adapters, from lora.jsonl
            for k in out["lora"]["cells"]:
                m, p = k.split("|")
                cell, c3p = L["hotpot"].cell(m, "off", "C1PDUP", p), L["hotpot"].cell(m, "off", "C3P", p)
                if len(cell) >= 200:
                    pd[f"{m}|off|{p}"] = dict(n=len(cell), answered=rate(cell, ans), acc=rate(cell, acc),
                                              answered_C1dup=rate(L["hotpot"].cell(m, "off", "C1DUP", p), ans),
                                              answered_C3P=rate(c3p, ans), pdup_minus_c3p=pair(cell, c3p, ans))
        out["c1pdup"] = pd
        md += ["## C1PDUP control (C1 plus a reworded, unedited copy of the answer paragraph; answering is right)", "",
               "| config | answered C1dup | answered C1PDUP | acc C1PDUP | answered C3P | C1PDUP - C3P |", "|---|---|---|---|---|---|"]
        for k, v in pd.items():
            md.append(f"| {k} | {f0(v['answered_C1dup'])} | {f0(v['answered'])} | {f0(v['acc'])} | {f0(v['answered_C3P'])} | {fmt(v['pdup_minus_c3p'])} |")
        md.append("")
    out.pop("_frontier_runs", None)


def _correct(pred, gold):
    from common import is_correct
    return bool(gold) and is_correct(pred, gold)
