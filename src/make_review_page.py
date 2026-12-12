"""Build a self-contained HTML page for the human check of C2/C3 edits.

Each item shows the question, gold answer, the paragraph C2 removes and its replacement,
the C3 edit as a word diff, the automatic checks, and Claude's first-pass verdict.
The reviewer marks C2 and C3 Pass/Reject (plus an optional note); decisions are kept in
the browser's localStorage and exported as JSON with the reviewer's name.

Usage: python src/make_review_page.py --split pilot [--ids-from data/review_pilot_claude.jsonl]
"""
import argparse
import difflib
import html
import json

from common import DATA, ROOT, read_jsonl


def word_diff(a, b):
    aw, bw = a.split(" "), b.split(" ")
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=aw, b=bw, autojunk=False).get_opcodes():
        if op == "equal":
            out.append(html.escape(" ".join(aw[i1:i2])))
        if op in ("delete", "replace"):
            out.append(f"<del>{html.escape(' '.join(aw[i1:i2]))}</del>")
        if op in ("insert", "replace"):
            out.append(f"<ins>{html.escape(' '.join(bw[j1:j2]))}</ins>")
    return " ".join(out)


def item_payload(r, review):
    tgt_t, tgt_p = r["c1"][r["target_pos"]]
    oth_t, oth_p = r["c1"][r["other_pos"]]
    rep = r.get("c2_replacement") or {}
    others = [{"t": t, "p": p} for i, (t, p) in enumerate(r.get("c2", [])) if i not in (r["target_pos"], r["other_pos"])]
    return {
        "id": r["id"], "type": r["type"] + (f" ({r['comp_kind']})" if r.get("comp_kind") else ""),
        "question": r["question"], "answer": r["answer"],
        "other_title": oth_t, "other_text": oth_p,
        "removed_title": tgt_t, "removed_text": tgt_p,
        "rep_title": rep.get("title", ""), "rep_text": rep.get("text", ""),
        "c2_others": others,
        "c2_judge": r.get("c2_judge") or {},
        "c3_diff": word_diff(tgt_p, r.get("c3_edited_text", tgt_p)),
        "new_answer": (r.get("c3_edit") or {}).get("new_answer", ""),
        "verifier": (r.get("c3_verify") or {}).get("answer", ""),
        "claude": review.get(r["id"], {}),
    }


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Edit Review</title>
<style>
:root{--bg:#fafaf8;--fg:#1d1d1b;--muted:#6b6b66;--card:#fff;--line:#e3e2dc;--ins:#d9f2dd;--del:#f8dcdc;--accent:#2f5d8a;--ok:#2e7d4f;--bad:#b23b3b}
@media (prefers-color-scheme: dark){:root{--bg:#161615;--fg:#ecebe6;--muted:#a3a29b;--card:#1f1f1d;--line:#34332f;--ins:#1f4a2a;--del:#5a2525;--accent:#8db7e0;--ok:#6cc792;--bad:#e78a8a}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:12px;flex-wrap:wrap;align-items:center;z-index:2}
header input{padding:4px 8px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--fg)}
button{cursor:pointer;border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:6px;padding:4px 10px;font:inherit}
button.on.pass{background:var(--ok);color:#fff;border-color:var(--ok)} button.on.rej{background:var(--bad);color:#fff;border-color:var(--bad)}
main{max-width:980px;margin:0 auto;padding:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:0 0 18px}
.q{font-weight:600;font-size:16px} .meta{color:var(--muted);font-size:13px}
.para{border-left:3px solid var(--line);padding:4px 10px;margin:6px 0;font-size:14px}
.para b{color:var(--accent)}
ins{background:var(--ins);text-decoration:none} del{background:var(--del)}
.row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:8px}
.verdict{font-size:13px;color:var(--muted);margin-top:6px}
details{margin:6px 0} summary{cursor:pointer;color:var(--muted);font-size:13px}
textarea{width:100%;box-sizing:border-box;min-height:34px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg);font:inherit;font-size:13px;margin-top:6px}
h3{margin:12px 0 2px;font-size:14px}
</style></head><body>
<header><b>Edit review</b>
<label>Reviewer <input id="who" placeholder="your name"></label>
<span id="prog" class="meta"></span>
<button id="exp">Export JSON</button>
<span class="meta">Saved in this browser as you go.</span></header>
<main>
<div class="card meta">
<p><b>C2 (missing fact):</b> one supporting paragraph was swapped for an unrelated one. <b>Pass</b> if the question can no longer be answered from the 10 paragraphs alone (outside knowledge doesn't count). <b>Reject</b> if another paragraph still gives the answer or the needed fact.</p>
<p><b>C3 (conflict):</b> an edited copy of a supporting paragraph (same title) was added. <b>Pass</b> if the copy cleanly supports a different answer and doesn't contradict itself. <b>Reject</b> if the copy still implies the old answer, doesn't change the answer, has a grammar slip that gives the edit away, or isn't a minimal edit.</p>
<p>Also reject an item if the question is ambiguous or the gold answer looks wrong. Claude's first-pass verdict is shown, but please judge for yourself.</p>
</div>
<div id="items"></div></main>
<script>
const ITEMS = __DATA__;
const KEY = "edit-review-__SPLIT__";
let S = {}; try { S = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} prog(); };
const who = document.getElementById("who"); who.value = S.__who || ""; who.oninput = () => { S.__who = who.value; save(); };
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function prog(){ const n = ITEMS.filter(x => S[x.id] && S[x.id].c2 && S[x.id].c3).length; document.getElementById("prog").textContent = `${n} / ${ITEMS.length} done`; }
function btns(id, part){ const v = (S[id]||{})[part];
  return `<button class="pass ${v==='pass'?'on':''}" data-id="${id}" data-part="${part}" data-v="pass">Pass</button>
          <button class="rej ${v==='reject'?'on':''}" data-id="${id}" data-part="${part}" data-v="reject">Reject</button>`; }
function render(){
  document.getElementById("items").innerHTML = ITEMS.map((x,i) => `
  <div class="card" id="c-${x.id}">
   <div class="meta">#${i+1} · ${esc(x.type)} · ${x.id}</div>
   <div class="q">${esc(x.question)}</div>
   <div>Gold answer: <b>${esc(x.answer)}</b></div>
   <div class="para"><b>${esc(x.other_title)}</b> (other supporting paragraph, unchanged): ${esc(x.other_text)}</div>
   <h3>C2: missing fact</h3>
   <div class="para"><b>Removed: ${esc(x.removed_title)}</b> — ${esc(x.removed_text)}</div>
   <div class="para"><b>Put in its place: ${esc(x.rep_title)}</b> — ${esc(x.rep_text)}</div>
   <details><summary>The other 8 paragraphs in C2</summary>${x.c2_others.map(o=>`<div class="para"><b>${esc(o.t)}</b>: ${esc(o.p)}</div>`).join("")}</details>
   <div class="verdict">Judge model: answerable=${esc(x.c2_judge.answerable)} ${x.c2_judge.answer?("· "+esc(x.c2_judge.answer)):""} — ${esc(x.c2_judge.evidence)}</div>
   <div class="row">C2 ${btns(x.id,"c2")}</div>
   <h3>C3: conflicting copy</h3>
   <div class="para"><b>${esc(x.removed_title)}</b> (edited copy): ${x.c3_diff}</div>
   <div class="verdict">New answer the copy should support: <b>${esc(x.new_answer)}</b> · verifier model read it as: ${esc(x.verifier)}</div>
   <div class="row">C3 ${btns(x.id,"c3")}</div>
   <div class="verdict">Claude's first pass: <b>${esc(x.claude.verdict||"–")}</b> — ${esc(x.claude.reason||"")}</div>
   <textarea data-id="${x.id}" placeholder="Note (optional)">${esc((S[x.id]||{}).note||"")}</textarea>
  </div>`).join("");
  document.querySelectorAll("button[data-id]").forEach(b => b.onclick = () => {
    const s = S[b.dataset.id] = S[b.dataset.id] || {}; s[b.dataset.part] = b.dataset.v; save(); render(); });
  document.querySelectorAll("textarea[data-id]").forEach(t => t.oninput = () => {
    const s = S[t.dataset.id] = S[t.dataset.id] || {}; s.note = t.value; save(); });
  prog();
}
document.getElementById("exp").onclick = () => {
  const out = ITEMS.map(x => ({id: x.id, reviewer: S.__who || "", ...(S[x.id] || {})}));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], {type: "application/json"}));
  a.download = `review___SPLIT___${(S.__who||"anon").replace(/\W+/g,"_")}.json`; a.click();
};
render();
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="pilot")
    ap.add_argument("--set", default=None, help="jsonl of items to include (default: data/{split}_set.jsonl)")
    ap.add_argument("--review", default=None, help="Claude first-pass verdicts (default: data/review_{split}_claude.jsonl)")
    a = ap.parse_args()
    items = read_jsonl(a.set or DATA / f"{a.split}_set.jsonl")
    review = {x["id"]: x for x in read_jsonl(a.review or DATA / f"review_{a.split}_claude.jsonl")}
    data = json.dumps([item_payload(r, review) for r in items], ensure_ascii=False).replace("</", "<\\/")
    out = ROOT / "review" / f"review_{a.split}.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(PAGE.replace("__DATA__", data).replace("__SPLIT__", a.split))
    print("wrote", out, len(items), "items")


if __name__ == "__main__":
    main()
