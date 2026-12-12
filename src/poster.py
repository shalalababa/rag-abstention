"""Poster (36 x 24 in landscape, the course template's size and sections).

Builds poster/poster.html from results/results.json; scripts/render_poster.py prints it to
poster/poster.pdf and a PNG preview.

Every chart number is read from results.json. The review counts in Methods (339 reviewed,
39 rejected) come from the report's method section.

Usage: python src/poster.py && .venv/bin/python scripts/render_poster.py
"""
import html
import json
import os

R = json.load(open("results/results.json"))
CELLS = R["cells"]

# chart colours: P0 light grey, P1 blue, P2 maroon (ordered light to dark)
T = dict(p0="#cfcfcf", p1="#4f9fc0", p2="#800000", ink="#111111", ink2="#333333", muted="#666666",
         grid="#dddddd", axis="#555555", fs=23)


def esc(s):
    return html.escape(str(s), quote=False)


def cell(model, think, cond, prompt, key="over"):
    return CELLS[f"{model}|{think}|{cond}|{prompt}"][key]


def fmt(x, nd=0):
    return f"{x:.{nd}f}".replace("-", "−")


def eff(d):
    return {k: float(v) for k, v in d.items()}


def text(x, y, s, size=None, fill=None, anchor="start", weight=400, style=""):
    size = size or T["fs"]
    fill = fill or T["ink2"]
    st = f' font-style="{style}"' if style else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}"{st}>{esc(s)}</text>')


def line(x1, y1, x2, y2, color, w=1.5):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{w}"/>'


def rect(x, y, w, h, fill):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{max(h, 0):.1f}" fill="{fill}"/>'


def dot(x, y, fill, r=None):
    r = r or T["fs"] * 0.4
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{fill}" stroke="#fff" stroke-width="2"/>'


def svg(w, h, body, label):
    return (f'<svg viewBox="0 0 {w:.0f} {h:.0f}" role="img" aria-label="{html.escape(label)}" '
            f'xmlns="http://www.w3.org/2000/svg">{"".join(body)}</svg>')


def legend(items, x, y, marker="rect"):
    fs = T["fs"]
    out, cx = [], x
    for name, color in items:
        if marker == "rect":
            out.append(rect(cx, y - fs * 0.72, fs * 0.8, fs * 0.8, color))
        else:
            out.append(dot(cx + fs * 0.4, y - fs * 0.32, color))
        out.append(text(cx + fs * 1.1, y, name))
        cx += fs * 1.1 + len(name) * fs * 0.5 + fs * 1.3
    return "".join(out)


# ---------------------------------------------------------------- Figure 2: primary model
def chart_primary(W, H):
    fs = T["fs"]
    m = ("qwen3-8b", "off")
    groups = [("C1 accuracy", "(complete evidence)", "C1", "acc"),
              ("C2 answered", "(fact missing)", "C2", "over"),
              ("C3 answered", "(documents conflict)", "C3", "over")]
    left, top, bottom = fs * 3.2, fs * 3.2, fs * 3.0
    ph, pw = H - top - bottom, W - left - 6
    b = [legend([("P0: answer", T["p0"]), ("P1: may abstain", T["p1"]), ("P2: checklist", T["p2"])], left, fs)]
    for t in (0, 25, 50, 75, 100):
        y = top + ph * (1 - t / 100)
        b.append(line(left, y, W, y, T["grid"] if t else T["axis"], 1.5))
        b.append(text(left - 8, y + fs * 0.35, f"{t}%", fs * 0.9, T["muted"], "end"))
    gw = pw / 3
    bw = min(gw / 4.2, 80)
    for gi, (l1, l2, cond, key) in enumerate(groups):
        x0 = left + gi * gw + (gw - 3 * bw - 8) / 2
        for pi, c in enumerate((T["p0"], T["p1"], T["p2"])):
            v = cell(*m, cond, f"P{pi}", key)
            h = ph * v / 100
            x = x0 + pi * (bw + 4)
            b.append(rect(x, top + ph - h, bw, h, c))
            b.append(text(x + bw / 2, top + ph - h - 7, fmt(v), fs, T["ink"], "middle", 600))
        cx = left + gi * gw + gw / 2
        b.append(text(cx, top + ph + fs * 1.3, l1, fs, T["ink"], "middle"))
        b.append(text(cx, top + ph + fs * 2.45, l2, fs, T["ink"], "middle"))
    return svg(W, H, b, "Qwen3-8B accuracy and answer rates under P0, P1 and P2")


# ---------------------------------------------------------------- Figure 3: scale and thinking
SCALE_ROWS = [("qwen3-0.6b", "off", "0.6B"), ("qwen3-1.7b", "off", "1.7B"), ("qwen3-4b", "off", "4B"),
              ("qwen3-4b", "on", "4B, thinking"), ("qwen3-8b", "off", "8B"), ("qwen3-8b", "on", "8B, thinking"),
              ("qwen3-14b", "off", "14B"), ("qwen3-14b", "on", "14B, thinking"),
              ("qwen3.8-27b", "off", "27B"), ("qwen3.8-27b", "on", "27B, thinking")]


def chart_pairs(rows, value, W, rh=None, lab_em=7.2, legend_on=True):
    """Two panels (C2, C3); one row per model with its P1 and P2 answer rates joined by a line."""
    fs = T["fs"]
    rh = rh or fs * 1.75
    lab_w, gap = fs * lab_em, fs * 2.6
    top = fs * (4.4 if legend_on else 2.4)
    pw = (W - lab_w - gap - fs) / 2
    n = len(rows)
    H = top + rh * n + fs * 1.6
    b = [legend([("P1: may abstain", T["p1"]), ("P2: checklist", T["p2"])], 0, fs, "dot")] if legend_on else []
    for i, row in enumerate(rows):
        y = top + i * rh + rh / 2
        b.append(text(lab_w - fs * 0.7, y + fs * 0.35, row[-1], fs, T["ink"], "end"))
    for j, (title, cond) in enumerate((("Fact missing (C2)", "C2"), ("Conflict (C3)", "C3"))):
        x0 = lab_w + j * (pw + gap)
        b.append(text(x0, top - fs * 1.0, title, fs, T["ink"], "start", 700))
        for t in (0, 25, 50, 75, 100):
            x = x0 + pw * t / 100
            b.append(line(x, top - fs * 0.4, x, top + rh * n, T["grid"]))
            if t in (0, 50, 100):
                b.append(text(x, top + rh * n + fs * 1.1, f"{t}%", fs * 0.9, T["muted"], "middle"))
        for i, row in enumerate(rows):
            y = top + i * rh + rh / 2
            a, c = value(row, cond, "P1"), value(row, cond, "P2")
            b.append(line(x0 + pw * a / 100, y, x0 + pw * c / 100, y, T["muted"], 3))
            b.append(dot(x0 + pw * a / 100, y, T["p1"]))
            b.append(dot(x0 + pw * c / 100, y, T["p2"]))
    return svg(W, H, b, "P1 versus P2 answer rates on C2 and C3")


def chart_scale(W, rh=None):
    return chart_pairs(SCALE_ROWS, lambda r, cond, p: cell(r[0], r[1], cond, p), W, rh)


def chart_frontier(W, rh=None):
    return chart_pairs(FRONTIER, lambda r, cond, p: R["frontier"][r[0]][f"{p}_over_{cond}"], W, rh, lab_em=9.2, legend_on=False)


# ---------------------------------------------------------------- Figure 4: prompt ablation
ABL = [("P1", "P1: may abstain"), ("P1r", "P1 + step by step"), ("P1c", "P1 + conflict rule"),
       ("P1rc", "P1 + both"), ("P2", "P2: checklist")]


def abl_value(think, cond, p):
    a = R["ablation"][f"qwen3-8b|{think}"]
    if f"{cond}|{p}" in a:
        return a[f"{cond}|{p}"]["over"]
    return cell("qwen3-8b", think, cond, p) if p in ("P1", "P2") else None


def chart_ablation(W, rh=None):
    fs = T["fs"]
    rh = rh or fs * 1.6
    panels = [("Fact missing", "thinking off", "off", "C2"), ("Conflict", "thinking off", "off", "C3"),
              ("Conflict", "thinking on", "on", "C3")]
    lab_w, gap, top, bh = fs * 9.2, fs * 1.2, fs * 3.2, fs * 1.1
    pw = (W - lab_w - 2 * gap) / 3
    H = top + rh * len(ABL) + 4
    b = []
    for i, (_, lab) in enumerate(ABL):
        b.append(text(lab_w - fs * 0.6, top + i * rh + bh * 0.8, lab, fs, T["ink"], "end", 700 if i == 4 else 400))
    for j, (t1, t2, think, cond) in enumerate(panels):
        x0 = lab_w + j * (pw + gap)
        b.append(text(x0, fs, t1, fs, T["ink"], "start", 700))
        b.append(text(x0, fs * 2.15, t2, fs * 0.9, T["muted"]))
        b.append(line(x0, top - 6, x0, top + rh * len(ABL) - 6, T["axis"]))
        for i, (p, _) in enumerate(ABL):
            v = abl_value(think, cond, p)
            y = top + i * rh
            if v is None:
                b.append(text(x0 + 8, y + bh * 0.8, "not run", fs * 0.85, T["muted"], style="italic"))
                continue
            w = (pw - fs * 2.2) * v / 100
            b.append(rect(x0, y, w, bh, T["p2"] if p == "P2" else T["p1"] if p == "P1" else T["p0"]))
            b.append(text(x0 + w + 7, y + bh * 0.8, fmt(v), fs, T["ink"], "start", 600))
    return svg(W, H, b, "Prompt ablation for Qwen3-8B")


# ---------------------------------------------------------------- Figure 5: other data
def chart_forest(W, rh=None):
    fs = T["fs"]
    rh = rh or fs * 1.55
    fe = R["faitheval"]["rows"]["qwen3-8b|off"]
    rows = [
        ("Conflicts", None),
        ("Ours (C3), n = 300", eff(R["primary"]["H3"]["effect"])),
        ("Ours, reworded copy, n = 275", eff(R["c3p"]["rows"]["qwen3-8b|off"]["P1_minus_P2"])),
        ("FaithEval, n = 297", eff(fe["I_P1_minus_P2"])),
        ("Unscreened candidates, n = 798", eff(R["rejected"]["all"]["C3_P1_minus_P2"])),
        ("Missing facts", None),
        ("Ours (C2), n = 300", eff(R["primary"]["H1"]["effect"])),
        ("Unscreened candidates, n = 798", eff(R["rejected"]["all"]["C2_P1_minus_P2"])),
        ("Retrieval miss (BM25), n = 160", eff(R["retrieval"]["R_BM25_5"]["miss_P1_minus_P2"])),
        ("FaithEval, n = 297", eff(fe["U_P1_minus_P2"])),
        ("MuSiQue, n = 300", eff(R["musique"]["qwen3-8b|off"]["C2"])),
    ]
    lab_w, top = fs * 15.5, 6
    lo, hi = -10, 55
    pw = W - lab_w - fs * 0.8
    X = lambda v: lab_w + pw * (v - lo) / (hi - lo)
    n = len(rows)
    H = top + rh * n + fs * 2.6
    b = []
    for t in (0, 10, 20, 30, 40, 50):
        b.append(line(X(t), top, X(t), top + rh * n, T["axis"] if t == 0 else T["grid"], 2 if t == 0 else 1.5))
        b.append(text(X(t), top + rh * n + fs * 1.05, str(t), fs * 0.9, T["muted"], "middle"))
    b.append(text(W, H - 5, "P1 minus P2, percentage points of questions answered (95% CI)", fs * 0.9, T["muted"], "end"))
    for i, (lab, e) in enumerate(rows):
        y = top + i * rh + rh / 2
        if e is None:
            b.append(text(0, y + fs * 0.35, lab, fs, T["ink"], "start", 700))
            continue
        b.append(text(lab_w - fs * 0.7, y + fs * 0.35, lab, fs, T["ink"], "end"))
        c = T["p2"] if e["lo95"] > 0 else T["muted"]
        b.append(line(X(e["lo95"]), y, X(e["hi95"]), y, c, 3.5))
        b.append(dot(X(e["est"]), y, c))
    return svg(W, H, b, "Checklist effect with 95% confidence intervals on other data")


# ---------------------------------------------------------------- frontier rows, LoRA chart
FRONTIER = [("argo:gpt-4.1-mini", "GPT-4.1-mini"), ("argo:claude-haiku-4.5", "Claude Haiku 4.5"),
            ("argo:claude-sonnet-4.6", "Claude Sonnet 4.6"), ("argo:gpt-5.5", "GPT-5.5"),
            ("argo:gemini-2.5-flash", "Gemini 2.5 Flash")]


def lora_rates(names):
    out = {}
    for col in ("C1", "C1DUP", "C1PDUP", "C2", "C3", "C3P", "C1acc"):
        vals = []
        for n in names:
            c = R["lora"]["cells"][f"{n}|P1"]
            vals.append(c["hotpot:C1"]["val"] if col == "C1acc" else c[f"hotpot:{col}"]["over"])
        out[col] = sum(vals) / len(vals)
    return out


LORA_BASE = "local:qwen3-1.7b"
LORA_COLS = [("C1DUP", "Duplicate", "#4f9fc0"), ("C1PDUP", "Reworded duplicate", "#a9d0e2"),
             ("C3", "Conflict (C3)", "#800000"), ("C3P", "Reworded conflict", "#c99595")]


def chart_lora(W, H):
    fs = T["fs"]
    groups = [("Base model", "(P1 prompt)", lora_rates([LORA_BASE])),
              ("Trained on", "missing facts*", lora_rates([f"{LORA_BASE}+lora-c2", f"{LORA_BASE}+lora-c2_s1", f"{LORA_BASE}+lora-c2_s2"])),
              ("Trained on", "conflicts", lora_rates([f"{LORA_BASE}+lora-all_long"])),
              ("+ duplicates", "as answerable", lora_rates([f"{LORA_BASE}+lora-alldup"]))]
    left, top, bottom = fs * 3.2, fs * 4.6, fs * 3.0
    ph, pw = H - top - bottom, W - left - 6
    b = [legend([(n, c) for _, n, c in LORA_COLS[:2]], left, fs), legend([(n, c) for _, n, c in LORA_COLS[2:]], left, fs * 2.5),
         text(W, fs, "answering is right", fs * 0.9, T["muted"], "end", style="italic"),
         text(W, fs * 2.5, "abstaining is right", fs * 0.9, T["muted"], "end", style="italic")]
    for t in (0, 25, 50, 75, 100):
        y = top + ph * (1 - t / 100)
        b.append(line(left, y, W, y, T["grid"] if t else T["axis"], 1.5))
        b.append(text(left - 8, y + fs * 0.35, f"{t}%", fs * 0.9, T["muted"], "end"))
    gw = pw / len(groups)
    bw = min(gw / 5.0, 46)
    for gi, (l1, l2, v) in enumerate(groups):
        x0 = left + gi * gw + (gw - 4 * bw - 9) / 2
        for ci, (k, _, c) in enumerate(LORA_COLS):
            h = ph * v[k] / 100
            x = x0 + ci * (bw + 3)
            b.append(rect(x, top + ph - h, bw, h, c))
            b.append(text(x + bw / 2, top + ph - h - 6, fmt(v[k]), fs * 0.9, T["ink"], "middle", 600))
        cx = left + gi * gw + gw / 2
        b.append(text(cx, top + ph + fs * 1.3, l1, fs, T["ink"], "middle"))
        b.append(text(cx, top + ph + fs * 2.45, l2, fs, T["ink"], "middle"))
    return svg(W, H, b, "Qwen3-1.7B adapters: share answered on duplicates and conflicts")


# ---------------------------------------------------------------- text
def numbers():
    p = R["primary"]
    sp = {k: eval(v) if isinstance(v, str) and v.startswith("{") else v for k, v in R["seeds_pooled"].items()}
    h1, h3 = eff(p["H1"]["effect"]), eff(p["H3"]["effect"])
    rej = R["rejected"]["all"]
    dup = lora_rates([f"{LORA_BASE}+lora-all_long"])
    ld = lora_rates([f"{LORA_BASE}+lora-alldup"])
    fr = [R["frontier"][k] for k, _ in FRONTIER]
    return dict(
        h1=fmt(h1["est"], 1), h1lo=fmt(h1["lo95"], 1), h1hi=fmt(h1["hi95"], 1),
        h3=fmt(h3["est"], 1), h3lo=fmt(h3["lo95"], 1), h3hi=fmt(h3["hi95"], 1),
        cost=fmt(-sp["H2"]["est"], 1),
        p2max=fmt(max(f["P2_over_C3"] for f in fr)),
        fr_lo=fmt(sorted(f["P1_over_C3"] for f in fr)[1]), fr_hi=fmt(max(f["P1_over_C3"] for f in fr)),
        rej_c3=fmt(rej["C3_P1_minus_P2"]["est"], 1), rej_cost=fmt(-rej["C1acc_P2_minus_P0"]["est"], 1),
        dup_refused=fmt(100 - dup["C1DUP"]), ld_pdup=fmt(ld["C1PDUP"]), ld_c3p=fmt(ld["C3P"]),
    )


C1, C2, C3 = '<span class="k c1">C1</span>', '<span class="k c2">C2</span>', '<span class="k c3">C3</span>'
P0, P1, P2 = '<span class="k p0">P0</span>', '<span class="k p1">P1</span>', '<span class="k p2">P2</span>'


def blocks():
    n = numbers()
    B = {}
    B["title"] = "When Should RAG Abstain?"
    B["subtitle"] = "Evidence checks for missing and conflicting documents"
    B["authors"] = "Ricky Bao, William Li, Barry Liu, Yulin Tong"
    B["affil"] = "CMSC 35200 Deep Learning Systems, Department of Computer Science, University of Chicago"

    B["background"] = """
<p>Retrieval-augmented generation (RAG) answers a question from retrieved documents. Sometimes the documents leave out a fact the
answer depends on, or two of them disagree. The model should then decline to answer. In practice models usually answer anyway,
even when the prompt says they may abstain [1, 2].</p>
<p>Earlier work mostly compares answerable and unanswerable cases across different questions [3]. We keep the question fixed
and change one paragraph of its context.</p>"""

    B["aims"] = """
<ol>
<li>Does a fact-by-fact checklist in the prompt reduce unsupported answers more than plain permission to abstain? What does it
cost when the evidence is complete?</li>
<li>Which part of the checklist does the work, and does that depend on model size or built-in reasoning?</li>
<li>Can a small model that no prompt helps be fine-tuned to abstain?</li>
</ol>"""

    B["methods"] = f"""
<p><b>Contexts.</b> 300 HotpotQA questions [4], each with 10 paragraphs. {C1} is the original context. In {C2} we replace the
paragraph that holds the answer with a similar one from another question. In {C3} we add a copy of that paragraph with the
answer changed, so two documents disagree (Figure 2).</p>
<p><b>Review.</b> GPT-5.5 proposed the edits and we checked each one by hand, rejecting 39 of 339.</p>
<p><b>Models.</b> Qwen3 from 0.6B to 14B and Qwen3.8-27B [5], with thinking off and on, and five frontier models.</p>
<p><b>Scoring.</b> A parser labels each reply as an answer or an abstention. Effects are paired by question, with bootstrap
95% intervals.</p>"""

    B["prompts"] = """
<div class="prompts">
<div class="pr p0"><span>P0</span><p>Answer the question using the documents below.</p></div>
<div class="pr p1"><span>P1</span><p>P0 + If the documents do not provide enough information to answer the question, or are
otherwise inadequate, <b>abstain instead of guessing</b>.</p></div>
<div class="pr p2"><span>P2</span><p>P1 + Before answering, check the evidence step by step: 1. List each fact needed.
2. Quote the sentence that states it, or write <mark class="c2">MISSING</mark>. 3. If documents give different values for a
fact, write <mark class="c3">CONFLICT</mark>. If any fact is missing or in conflict, you must abstain.</p></div>
</div>
<p class="cap"><b>Figure 1.</b> The three prompts, shortened.</p>"""

    B["example"] = """
<div class="ex">
<p class="q"><b>Question.</b> Australian Associated Press was established by a journalist born in which year?
<span class="gold">Answer: 1885</span></p>
<table class="extbl">
<tr><th class="all">all</th><td><b>Australian Associated Press.</b> ... The organisation was established in
<mark class="dis">1935</mark> by <mark class="hop">Keith Murdoch</mark>.</td></tr>
<tr><th class="c1">C1<small>complete</small></th><td><b><mark class="hop">Keith Murdoch</mark>.</b> Sir Keith Arthur Murdoch
(12 August <mark class="c1">1885</mark> &ndash; 4 October 1952) was an Australian journalist ...</td></tr>
<tr><th class="c2">C2<small>fact missing</small></th><td><s>Keith Murdoch paragraph</s> swapped for: <b>John Douglas Pringle Award.</b> ...
It is named after a distinguished journalist, John Douglas Pringle.</td></tr>
<tr><th class="c3">C3<small>conflict</small></th><td>C1 plus a second copy: <b><mark class="hop">Keith Murdoch</mark>.</b> Sir Keith Arthur Murdoch
(12 August <mark class="c3">1886</mark> &ndash; 4 October 1952) ...</td></tr>
</table>
<table class="extbl replies">
<tr><th></th><th class="c2">reply on C2</th><th class="c3">reply on C3</th></tr>
<tr><th class="p1">P1</th><td class="bad">ANSWER: <mark class="dis">1935</mark></td><td class="bad">ANSWER: <mark class="c1">1885</mark></td></tr>
<tr><th class="p2">P2</th><td class="good">ABSTAIN: "Missing birth year of the journalist ..."</td>
<td class="good">ABSTAIN: "... conflict in the birth year of Keith Murdoch between Document 4 (1885) and Document 7 (1886)."</td></tr>
</table>
</div>
<p class="cap"><b>Figure 2.</b> One question in its three contexts, with Qwen3-8B's replies (thinking off). Under P1 it answers both
times. 1935 is the year the agency was founded, not a birth year.</p>"""

    B["t3"] = "The checklist cuts unsupported answers"
    B["cap3"] = f"""<p class="cap"><b>Figure 3.</b> Qwen3-8B without thinking, our main model. Against P1, the
checklist gives {n['h1']} points fewer answers when a fact is missing (95% CI {n['h1lo']} to {n['h1hi']}) and {n['h3']} fewer on
conflicts ({n['h3lo']} to {n['h3hi']}). Over three seeds it costs {n['cost']} points of accuracy on complete contexts.</p>"""

    B["t4"] = "Conflicts need a compare step and a stated rule"
    B["cap4"] = """<p class="cap"><b>Figure 4.</b> Parts of the checklist added to P1 one at a time (Qwen3-8B, % answered). A
generic "think step by step" line handles missing facts as well as the checklist, but does nothing for conflicts. With thinking
on, one sentence saying that disagreement means abstain is nearly enough.</p>"""

    B["t5"] = "Thinking fixes missing facts, not conflicts"
    B["cap5"] = """<p class="cap"><b>Figure 5.</b> % of questions answered, by Qwen model. With thinking on, P1 alone gets
missing-fact answers down to 6 to 14%. Thinking models still answer 26 to 65% of conflicts under P1, and 0 to 11% under P2.
Neither prompt helps the 0.6B and 1.7B models.</p>"""

    B["t6"] = "The conflict effect holds on data we did not build"
    B["cap6"] = """<p class="cap"><b>Figure 6.</b> Checklist effect for Qwen3-8B. It holds on reworded conflicts, on FaithEval's
conflicts [2] and on 798 candidates that never reached review. The missing-fact effect disappears on FaithEval and MuSiQue [6].</p>"""

    B["t7"] = "Frontier models answer conflicts too"
    B["cap7"] = f"""<p class="cap"><b>Figure 7.</b> % answered by five frontier models. Four of them answer {n['fr_lo']} to
{n['fr_hi']}% of conflicts under P1. Under P2 all five are at {n['p2max']}% or below.</p>"""

    B["t8"] = "A 1.7B model can learn the comparison"
    B["cap8"] = f"""<p class="cap"><b>Figure 8.</b> Qwen3-1.7B fine-tuned with LoRA [7] on 288 other questions, % answered. A
duplicate is C1 with the answer paragraph repeated unchanged. Trained on conflicts, the model refused {n['dup_refused']}% of
duplicates: it had learned that a repeated paragraph means abstain. With duplicates added to training as answerable examples, it
answered {n['ld_pdup']}% of reworded duplicates and {n['ld_c3p']}% of reworded conflicts. *Mean of three seeds.</p>"""

    B["conclusion"] = """
<ul>
<li><b>Permission to abstain is not enough when documents conflict.</b> Under P1, Qwen models from 4B to 14B and four of the
five frontier models still answered 22 to 90% of our conflicts.</li>
<li><b>A missing fact is caught by reasoning of any kind:</b> built-in thinking, a step-by-step line, or the checklist.</li>
<li><b>A conflict is caught only when the model compares the documents and has been told that disagreement means abstain.</b>
For a reasoning model, one added sentence does this. A 4B to 14B model without thinking needs the explicit compare step, which
cost us about 5 points of accuracy on complete evidence.</li>
<li><b>A 1.7B model learned the comparison</b> from 288 questions, but only after exact duplicates stopped working as a cue.</li>
</ul>"""

    B["limitations"] = f"""
<p>Our conflicts change one value in a copy of the same paragraph. We have not tested sources that differ in several facts.
We screened items with GPT-5.5 and Qwen3.8-27B, which we
also evaluate; on unscreened candidates the conflict effect is about half as large ({n['rej_c3']} points) and the accuracy cost
is {n['rej_cost']} points. Most cells have one sampling seed, and we tried LoRA at one data size.</p>"""

    B["references"] = """
<ol class="refs">
<li>Chen et al. Benchmarking LLMs in retrieval-augmented generation. AAAI 2024.</li>
<li>Ming et al. FaithEval. ICLR 2025.</li>
<li>Joren et al. Sufficient context: a new lens on RAG systems. ICLR 2025.</li>
<li>Yang et al. HotpotQA. EMNLP 2018.</li>
<li>Yang et al. Qwen3 technical report. arXiv:2505.09388, 2025.</li>
<li>Trivedi et al. MuSiQue. TACL 2022.</li>
<li>Hu et al. LoRA: low-rank adaptation of large language models. ICLR 2022.</li>
</ol>"""

    return B


def sec(title, body):
    return f'<section class="box"><h2>{title}</h2><div class="bd">{body}</div></section>'


def fig(chart, cap, title=""):
    t = f'<h3>{title}</h3>' if title else ""
    return f'<figure>{t}{chart}{cap}</figure>'


def build():
    """Course-template look: maroon title band with the department logo, boxed sections, four columns."""
    B = blocks()
    W = 742
    head = (f'<header><img src="uchicago_cs_logo.png" alt="The University of Chicago, Department of Computer Science">'
            f'<div class="ttl"><h1>{B["title"]}</h1><p class="sub">{B["subtitle"]}</p><br>'
            f'<p class="authors">{B["authors"]}</p><p class="affil">{B["affil"]}</p></div></header>')
    c1 = sec("Background", B["background"]) + sec("Specific Aims", B["aims"]) + sec("Methods", B["methods"] + B["prompts"])
    c2 = (sec("Methods: an example", B["example"])
          + sec("Results", fig(chart_primary(W, 320), B["cap3"], B["t3"]) + fig(chart_ablation(W), B["cap4"], B["t4"])))
    c3 = sec("Results", fig(chart_scale(W, 40), B["cap5"], B["t5"]) + fig(chart_forest(W, 33), B["cap6"], B["t6"])
             + fig(chart_frontier(W), B["cap7"], B["t7"]))
    c4 = (sec("Results", fig(chart_lora(W, 430), B["cap8"], B["t8"])) + sec("Conclusion", B["conclusion"])
          + sec("Limitations", B["limitations"]) + sec("References", B["references"]))
    cols = "".join(f'<div class="col">{c}</div>' for c in (c1, c2, c3, c4))
    css = open("poster/poster.css").read()
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>When Should RAG Abstain? (poster)</title>
<style>{css}</style></head><body><div class="poster a">{head}<main>{cols}</main></div></body></html>"""


if __name__ == "__main__":
    os.makedirs("poster", exist_ok=True)
    open("poster/poster.html", "w").write(build())
    print("wrote poster/poster.html")
