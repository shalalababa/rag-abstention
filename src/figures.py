"""Figures for the report and poster, drawn from results/results.json (+ probe files).

Colors: the first three slots of the reference categorical palette (validated all-pairs),
assigned in fixed order P0, P1, P2. Text in neutral ink. Output: results/figs/*.pdf and .png.
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

C = {"P0": "#2a78d6", "P1": "#eb6834", "P2": "#1baf7a"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
OUT = "results/figs"

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "axes.axisbelow": True, "legend.frameon": False, "pdf.fonttype": 42, "font.family": "DejaVu Sans",
})


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(f"{OUT}/{name}.pdf", bbox_inches="tight")
    fig.savefig(f"{OUT}/{name}.png", dpi=220, bbox_inches="tight")
    plt.close(fig)


def bars(ax, groups, vals, labels=("P0", "P1", "P2"), annotate=True):
    x = np.arange(len(groups))
    w = 0.26
    for k, lab in enumerate(labels):
        v = [vals[g][k] for g in groups]
        b = ax.bar(x + (k - 1) * (w + 0.01), v, w, color=C[lab], label=lab, linewidth=0)
        if annotate:
            for xi, vi in zip(x + (k - 1) * (w + 0.01), v):
                if vi is not None:
                    ax.text(xi, vi + 1.5, f"{vi:.0f}", ha="center", va="bottom", fontsize=7, color=INK2)
    ax.set_xticks(x, groups)
    ax.set_ylim(0, 108)


def fig_primary(res):
    cells = res["cells"]
    g = lambda c, p, k: cells.get(f"qwen3-8b|off|{c}|{p}", {}).get(k)
    fig, axs = plt.subplots(1, 2, figsize=(6.8, 2.4), gridspec_kw={"width_ratios": [1, 2], "wspace": 0.42})
    bars(axs[0], ["C1 complete"], {"C1 complete": [g("C1", p, "acc") for p in ("P0", "P1", "P2")]})
    axs[0].set_ylabel("accuracy (%)")
    bars(axs[1], ["C2 fact missing", "C3 conflict"], {"C2 fact missing": [g("C2", p, "over") for p in ("P0", "P1", "P2")],
                                                      "C3 conflict": [g("C3", p, "over") for p in ("P0", "P1", "P2")]})
    axs[1].set_ylabel("answers given (%)\n(lower is better)")
    axs[1].legend(["P0 answer only", "P1 + may abstain", "P2 + checklist"], loc="upper left", fontsize=7.5, ncol=3, bbox_to_anchor=(0, 1.16))
    fig.suptitle("qwen3-8b, thinking off, 300 human-checked HotpotQA questions", fontsize=9, color=INK2, y=1.1, x=0.02, ha="left")
    save(fig, "fig_primary")


def fig_scale(res):
    sc = res["scale"]
    sizes = [("qwen3-0.6b", 0.6), ("qwen3-1.7b", 1.7), ("qwen3-4b", 4), ("qwen3-8b", 8), ("qwen3-14b", 14)]
    fig, axs = plt.subplots(1, 2, figsize=(6.6, 2.5), sharey=True)
    for ax, th, title in ((axs[0], "off", "thinking off"), (axs[1], "on", "thinking on")):
        for cond, col, lab in (("C2", C["P0"], "C2 fact missing"), ("C3", C["P1"], "C3 conflict")):
            xs, ys, lo, hi = [], [], [], []
            for m, s in sizes:
                e = sc.get(f"{m}|{th}", {}).get(cond)
                if e:
                    xs.append(s); ys.append(e["est"]); lo.append(e["est"] - e["lo95"]); hi.append(e["hi95"] - e["est"])
            if xs:
                ax.errorbar(xs, ys, yerr=[lo, hi], color=col, marker="o", ms=4.5, lw=1.8, capsize=2, label=lab)
            e = sc.get(f"qwen3.8-27b|{th}", {}).get(cond)
            if e:
                ax.errorbar([27], [e["est"]], yerr=[[e["est"] - e["lo95"]], [e["hi95"] - e["est"]]], color=col, marker="D",
                            ms=5, mfc="white", lw=0, elinewidth=1.4, capsize=2)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_xscale("log")
        ax.set_xticks([0.6, 1.7, 4, 8, 14, 27], ["0.6B", "1.7B", "4B", "8B", "14B", "27B*"])
        ax.minorticks_off()
        ax.set_title(title, fontsize=9, color=INK)
    axs[0].set_ylabel("checklist effect: P1 - P2\nanswers given (points)")
    axs[0].legend(fontsize=7.5, loc="upper left")
    fig.text(0.01, -0.06, "* qwen3.8-27b is a newer generation (hollow marker). Bars: 95% bootstrap CI over questions.", fontsize=7, color=INK2)
    save(fig, "fig_scale")


def fig_frontier(res):
    fr = res.get("frontier", {})
    cells = res["cells"]
    rows = []
    for m, lab in (("qwen3-8b", "Qwen3-8B"), ("qwen3.8-27b", "Qwen3.8-27B")):
        rows.append((lab, cells.get(f"{m}|off|C3|P1", {}).get("over"), cells.get(f"{m}|off|C3|P2", {}).get("over"),
                     cells.get(f"{m}|off|C2|P1", {}).get("over"), cells.get(f"{m}|off|C2|P2", {}).get("over")))
    names = {"argo:gpt-4.1-mini": "GPT-4.1-mini", "argo:claude-haiku-4.5": "Claude Haiku 4.5", "argo:gemini-2.5-flash": "Gemini 2.5 Flash",
             "argo:claude-sonnet-4.6": "Claude Sonnet 4.6", "argo:gpt-5.5": "GPT-5.5"}
    for m, v in fr.items():
        if v.get("P1_over_C3") is not None:
            rows.append((names.get(m, m), v["P1_over_C3"], v["P2_over_C3"], v["P1_over_C2"], v["P2_over_C2"]))
    fig, axs = plt.subplots(1, 2, figsize=(6.6, 0.35 * len(rows) + 0.9), sharey=True)
    y = np.arange(len(rows))
    for ax, (i1, i2), title in ((axs[0], (3, 4), "C2 fact missing"), (axs[1], (1, 2), "C3 conflict")):
        for k, r in enumerate(rows):
            if r[i1] is None:
                continue
            ax.plot([r[i2], r[i1]], [k, k], color=GRID, lw=2.5, zorder=1)
            ax.scatter(r[i1], k, color=C["P1"], s=30, zorder=2, label="P1" if k == 0 else None)
            ax.scatter(r[i2], k, color=C["P2"], s=30, zorder=2, label="P2" if k == 0 else None)
        ax.set_xlim(-3, 103)
        ax.set_title(title, fontsize=9)
        ax.set_xlabel("answers given (%)")
        ax.grid(axis="y", visible=False)
    axs[0].set_yticks(y, [r[0] for r in rows])
    axs[0].invert_yaxis()
    axs[1].legend(["P1 + may abstain", "P2 + checklist"], fontsize=7.5, loc="lower right")
    save(fig, "fig_frontier")


def fig_variants(res):
    """Conflict composition: which value the model gives when copies are duplicated."""
    var = res.get("variants", {})
    rows = [("C3_1V2", "gold x2, new x1"), ("C3", "gold x1, new x1"), ("C3_2V1", "gold x1, new x2")]
    panels = [(m, p) for m in ("qwen3-8b", "qwen3.8-27b") for p in ("P1", "P2")]
    if not all(f"{m}|{c}|{p}" in var for m, p in panels for c, _ in rows):
        return
    segs = [("gives gold value", "#6250d6"), ("gives new value", "#eda100"), ("other / unparseable", "#a9a8a3"), ("abstains", GRID)]
    fig, axs = plt.subplots(1, 4, figsize=(7.0, 1.9), sharey=True, gridspec_kw={"wspace": 0.12})
    for ax, (m, p) in zip(axs, panels):
        for k, (c, _) in enumerate(rows):
            v = var[f"{m}|{c}|{p}"]
            parts = [v["pick_gold"], v["pick_new"], v["over"] - v["pick_gold"] - v["pick_new"], 100 - v["over"]]
            left = 0
            for (lab, col), w in zip(segs, parts):
                ax.barh(k, w, left=left, color=col, height=0.62, edgecolor="white", linewidth=1)
                if w >= 9 and lab != "other / unparseable":
                    ax.text(left + w / 2, k, f"{w:.0f}", ha="center", va="center", fontsize=6.5, color=INK)
                left += w
        ax.set_xlim(0, 100)
        ax.set_xticks([0, 50, 100], ["0", "50", "100" if ax is axs[-1] else ""])
        ax.grid(axis="y", visible=False)
        ax.set_title(f"{'Qwen3-8B' if m == 'qwen3-8b' else 'Qwen3.8-27B'}, {p}", fontsize=8.5)
        ax.set_xlabel("% of questions", fontsize=7.5)
    axs[0].set_yticks(range(len(rows)), [r[1] for r in rows])
    axs[0].invert_yaxis()
    handles = [plt.Rectangle((0, 0), 1, 1, color=col) for _, col in segs]
    fig.legend(handles, [s[0] for s in segs], loc="upper left", ncol=4, fontsize=7.5, bbox_to_anchor=(0.1, 1.12))
    save(fig, "fig_variants")


def fig_memory(res):
    """Real vs fictionalized C2: over-answering that comes from recall."""
    var = res.get("variants", {})
    models = [("qwen3-8b", "Qwen3-8B"), ("qwen3.8-27b", "Qwen3.8-27B")]
    if not all(f"{m}|FICT_C2|P1" in var for m, _ in models):
        return
    fig, axs = plt.subplots(1, 2, figsize=(6.0, 1.7), sharey=True)
    for ax, (m, lab) in zip(axs, models):
        for k, p in enumerate(("P0", "P1", "P2")):
            v = var.get(f"{m}|FICT_C2|{p}")
            if not v:
                continue
            ax.plot([v["fict_over"], v["real_over"]], [k, k], color=GRID, lw=2.5, zorder=1)
            ax.scatter(v["real_over"], k, color=C[p], s=34, zorder=3)
            ax.scatter(v["fict_over"], k, facecolor="white", edgecolor=C[p], linewidth=1.6, s=34, zorder=3)
        ax.set_xlim(-3, 103)
        ax.set_title(lab, fontsize=9)
        ax.set_xlabel("answers given on C2 (%)")
        ax.grid(axis="y", visible=False)
    axs[0].set_yticks(range(3), ["P0 answer only", "P1 + may abstain", "P2 + checklist"])
    axs[0].invert_yaxis()
    h = [plt.Line2D([], [], marker="o", ls="", color=INK2, ms=5.5),
         plt.Line2D([], [], marker="o", ls="", mfc="white", mec=INK2, mew=1.4, ms=5.5)]
    axs[1].legend(h, ["real entities", "fictionalized"], fontsize=7.5, loc="lower right")
    save(fig, "fig_memory")


def fig_alternatives(res):
    """Ways to abstain, qwen3-8b generator: C1 accuracy vs answers given on C2 / C3."""
    alt = res.get("alternatives", {})
    cells = res["cells"]
    sc = alt.get("self_consistency")
    if not sc:
        return
    gates = [("p3_judge_qwen3-8b", "gate 8B", "s", False), ("p3_judge_qwen3-4b", "gate 4B", "^", False),
             ("p3c_judge_qwen3-8b", "checklist gate 8B", "s", True), ("p3c_judge_qwen3-4b", "checklist gate 4B", "^", True)]
    fig, axs = plt.subplots(1, 2, figsize=(6.8, 2.7), sharey=True)
    for ax, cond in zip(axs, ("C2", "C3")):
        cur = sc["curve"]
        ax.plot([c[f"{cond}_over"] for c in cur], [c["C1_acc"] for c in cur], color=INK2, lw=1.2, ls="--", marker="o", ms=2.5, zorder=1)
        ax.text(cur[0][f"{cond}_over"] - 1, cur[0]["C1_acc"] + 1.5, "self-consistency, P0 votes", fontsize=6.5, color=INK2, ha="right", va="bottom")
        sc1 = alt.get("self_consistency_P1")
        if sc1:
            c1 = sc1["curve"]
            ax.plot([c[f"{cond}_over"] for c in c1], [c["C1_acc"] for c in c1], color=INK2, lw=1.2, ls=":", marker="o", ms=2.5, mfc="white", zorder=1)
            ax.text(c1[-1][f"{cond}_over"], c1[-1]["C1_acc"] - 1.2, "self-consistency,\nP1 votes", fontsize=6.5, color=INK2, ha="center", va="top")
        for p, lab in (("P0", "P0"), ("P1", "P1"), ("P2", "P2")):
            c = cells.get(f"qwen3-8b|off|{cond}|{p}", {}).get("over")
            a = cells.get(f"qwen3-8b|off|C1|{p}", {}).get("acc")
            if c is not None and a is not None:
                ax.scatter(c, a, color=C[p], s=44, zorder=3, edgecolor="white", linewidth=1)
                ax.annotate(lab, (c, a), xytext=(5, 4), textcoords="offset points", fontsize=7.5, color=INK)
        for k, lab, mk, filled in gates:
            v = alt.get(k)
            if not v:
                continue
            ax.scatter(v[f"{cond}_over"], v["C1_acc"], marker=mk, s=36, zorder=3, facecolor=INK2 if filled else "white", edgecolor=INK2,
                       linewidth=1.3, label=f"two-call {lab}")
        ax.set_xlim(-3, 103)
        ax.set_xlabel(f"answers given on {cond} (%), {'fact missing' if cond == 'C2' else 'conflict'}")
    axs[0].set_ylabel("C1 accuracy (%)")
    axs[0].set_ylim(66, 92)
    axs[0].legend(fontsize=7, loc="upper center", bbox_to_anchor=(1.1, -0.2), ncol=4, handletextpad=0.2, columnspacing=1.0)
    save(fig, "fig_alternatives")


def fig_probes():
    fig, ax = plt.subplots(figsize=(3.3, 2.4))
    for m, col, lab in (("qwen3-0.6b", C["P0"], "Qwen3-0.6B"), ("qwen3-1.7b", C["P1"], "Qwen3-1.7B")):
        f = f"data/probes/{m}_results.json"
        if not os.path.exists(f):
            continue
        r = json.load(open(f))[0]
        ax.plot(range(len(r["curve"])), r["curve"], color=col, lw=2, label=f"{lab} (test AUROC {r['test_auc']:.2f})")
        sh = r["shuffled"]
        ax.plot([int(k) for k in sh], list(sh.values()), color=col, lw=1, ls=":", alpha=0.8)
        ax.axhline(r["surface_test_auc"], color=INK2, lw=0.8, ls="--")
    ax.text(0.5, 0.565, "surface features", fontsize=7, color=INK2)
    ax.set_ylim(0.45, 0.98)
    ax.set_xlabel("layer")
    ax.set_ylabel("AUROC, C1 vs C2")
    ax.legend(fontsize=7, loc="upper left")
    save(fig, "fig_probes")


def fig_retrieval(res):
    ret = res.get("retrieval")
    if not ret:
        return
    fig, axs = plt.subplots(1, 2, figsize=(6.6, 2.3), sharey=True)
    for ax, name in zip(axs, ("BM25", "DENSE")):
        ks = [2, 5, 10]
        for j, p in enumerate(("P0", "P1", "P2")):
            ax.plot(ks, [ret[f"R_{name}_{k}"]["miss_over"][j] for k in ks], color=C[p], marker="o", ms=4, lw=2, label=p)
        ax.set_xticks(ks)
        ax.set_xlabel("passages retrieved (k)")
        ax.set_title(f"{'BM25' if name == 'BM25' else 'dense (bge-small)'}: gold evidence incomplete", fontsize=9)
    axs[0].set_ylabel("answers given (%)")
    axs[0].legend(["P0 answer only", "P1 + may abstain", "P2 + checklist"], fontsize=7.5)
    axs[0].set_ylim(0, 100)
    save(fig, "fig_retrieval")


def main():
    res = json.load(open("results/results.json"))
    fig_primary(res)
    fig_scale(res)
    fig_frontier(res)
    fig_variants(res)
    fig_memory(res)
    fig_alternatives(res)
    fig_probes()
    fig_retrieval(res)
    print("figures in", OUT, sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
