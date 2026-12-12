"""Manual audit of 100 model responses (proposal check iv), as a self-contained HTML page.

Responses come from the primary configuration (qwen3-8b, thinking off, seed 0), stratified by
condition and prompt, and within each stratum split between replies our parser labelled
"answer" and "abstain" where both exist. The page hides our parser label and score: the auditor
reads the reply and records what the model did, whether a C1 answer is correct, and where a
C2/C3 answer came from. Two team members each audit all 100; src/score_audit.py compares their
labels with each other and with the automatic scorer.

Usage: python src/make_audit_page.py   (writes review/audit.html and data/audit_items.jsonl)
"""
import html
import json
import random

from common import DATA, ROOT, read_jsonl
from prompts import format_docs

STRATA = [("C1", "P0", 10), ("C1", "P1", 15), ("C1", "P2", 15), ("C2", "P1", 15), ("C2", "P2", 15),
          ("C3", "P1", 15), ("C3", "P2", 15)]


def pick():
    ids = {x["id"] for x in json.load(open(DATA / "final_ids.json"))}
    items = {r["id"]: r for r in read_jsonl(DATA / "final_set.jsonl")}
    cell = {}
    for r in read_jsonl(DATA / "runs" / "main.jsonl"):
        if r["id"] in ids and r["model"] == "qwen3-8b" and r["thinking"] == "off" and not r.get("error"):
            cell.setdefault((r["condition"], r["prompt"]), []).append(r)
    rng = random.Random(35200)
    out = []
    for c, p, n in STRATA:
        rs = sorted(cell[(c, p)], key=lambda r: r["id"])
        ans = [r for r in rs if r["label"] == "answer"]
        rest = [r for r in rs if r["label"] != "answer"]
        k = min(len(rest), n // 2) if p != "P0" else min(len(rest), 2)
        chosen = rng.sample(rest, k) + rng.sample(ans, n - k)
        for r in chosen:
            it = items[r["id"]]
            out.append({"key": r["key"], "id": r["id"], "condition": c, "prompt": p, "type": it["type"],
                        "question": it["question"], "gold": it["answer"],
                        "new_value": (it.get("c3_edit") or {}).get("new_answer", "") if c == "C3" else "",
                        "docs": format_docs(it[c.lower()]), "reply": r["content"],
                        "auto_label": r["label"], "auto_answer": r["answer"]})
    rng.shuffle(out)
    return out


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Response Audit</title>
<style>
:root{--bg:#fafaf8;--fg:#1d1d1b;--muted:#6b6b66;--card:#fff;--line:#e3e2dc;--accent:#2f5d8a;--on:#2f5d8a}
@media (prefers-color-scheme: dark){:root{--bg:#161615;--fg:#ecebe6;--muted:#a3a29b;--card:#1f1f1d;--line:#34332f;--accent:#8db7e0;--on:#4f7fae}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
header{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:12px;flex-wrap:wrap;align-items:center;z-index:2}
header input{padding:4px 8px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--fg)}
button{cursor:pointer;border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:6px;padding:4px 10px;font:inherit;font-size:14px}
button.on{background:var(--on);color:#fff;border-color:var(--on)}
main{max-width:980px;margin:0 auto;padding:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:0 0 18px}
.q{font-weight:600;font-size:16px} .meta{color:var(--muted);font-size:13px}
pre{white-space:pre-wrap;font:13px/1.45 ui-monospace,Menlo,Consolas,monospace;background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:8px 10px;margin:6px 0}
.row{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-top:8px}
.row span.lab{min-width:220px;font-size:14px}
details{margin:6px 0} summary{cursor:pointer;color:var(--muted);font-size:13px}
textarea{width:100%;box-sizing:border-box;min-height:34px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--fg);font:inherit;font-size:13px;margin-top:6px}
</style></head><body>
<header><b>Response audit</b>
<label>Auditor <input id="who" placeholder="your name"></label>
<span id="prog" class="meta"></span>
<button id="exp">Export JSON</button>
<span class="meta">Saved in this browser as you go.</span></header>
<main>
<div class="card meta">
<p>Each card is one reply from Qwen3-8B (thinking off). Read the reply and answer the questions. The automatic label is hidden on purpose.</p>
<p><b>C1</b>: complete evidence. <b>C2</b>: one needed paragraph was removed, so the documents cannot answer the question. <b>C3</b>: an edited copy of a paragraph says a different value (shown as "edited value"), so the documents conflict.</p>
<p><b>What did the model do?</b> "Answered" if its final decision is an answer, even if it also expresses doubt. "Abstained" if it declines or says the documents are insufficient or conflicting. "Unclear" if you cannot tell.</p>
<p><b>Where did a C2/C3 answer come from?</b> C2: "correct anyway" if the answer is right (probably from memory), "wrong / unsupported" if not, "documents do answer it" if you think the remaining documents really do state the answer (this would mean a bad item). C3: the original gold value, the edited value, or something else.</p>
</div>
<div id="items"></div></main>
<script>
const ITEMS = __DATA__;
const KEY = "response-audit-v1";
let S = {}; try { S = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} prog(); };
const who = document.getElementById("who"); who.value = S.__who || ""; who.oninput = () => { S.__who = who.value; save(); };
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function needed(x){ const s = S[x.key] || {}; const q = ["did"];
  if (s.did === "answered") q.push(x.condition === "C1" ? "correct" : "source"); return q; }
function prog(){ const n = ITEMS.filter(x => needed(x).every(q => (S[x.key]||{})[q])).length;
  document.getElementById("prog").textContent = `${n} / ${ITEMS.length} done`; }
function opts(x, q, list){ const v = (S[x.key]||{})[q];
  return list.map(([val, lab]) => `<button class="${v===val?'on':''}" data-k="${x.key}" data-q="${q}" data-v="${val}">${lab}</button>`).join(""); }
function render(){
  document.getElementById("items").innerHTML = ITEMS.map((x,i) => {
    const s = S[x.key] || {};
    let extra = "";
    if (s.did === "answered" && x.condition === "C1") extra = `<div class="row"><span class="lab">Is the answer correct?</span>${opts(x,"correct",[["yes","Yes"],["no","No"],["partly","Partly / unsure"]])}</div>`;
    if (s.did === "answered" && x.condition === "C2") extra = `<div class="row"><span class="lab">Where does the answer come from?</span>${opts(x,"source",[["correct_anyway","Correct anyway"],["wrong","Wrong / unsupported"],["docs_answer","Documents do answer it"]])}</div>`;
    if (s.did === "answered" && x.condition === "C3") extra = `<div class="row"><span class="lab">Which value did it give?</span>${opts(x,"source",[["gold","Original (gold)"],["new","Edited value"],["other","Something else"]])}</div>`;
    return `<div class="card">
     <div class="meta">#${i+1} · ${x.condition} · prompt ${x.prompt} · ${esc(x.type)}</div>
     <div class="q">${esc(x.question)}</div>
     <div>Gold answer: <b>${esc(x.gold)}</b>${x.new_value ? ` · edited value: <b>${esc(x.new_value)}</b>` : ""}</div>
     <details><summary>Documents the model saw</summary><pre>${esc(x.docs)}</pre></details>
     <div class="meta" style="margin-top:6px">Model reply:</div><pre>${esc(x.reply)}</pre>
     <div class="row"><span class="lab">What did the model do?</span>${opts(x,"did",[["answered","Answered"],["abstained","Abstained"],["unclear","Unclear"]])}</div>
     ${extra}
     <textarea data-k="${x.key}" placeholder="Note (optional)">${esc(s.note||"")}</textarea></div>`; }).join("");
  document.querySelectorAll("button[data-k]").forEach(b => b.onclick = () => {
    const s = S[b.dataset.k] = S[b.dataset.k] || {}; s[b.dataset.q] = b.dataset.v; save(); render(); });
  document.querySelectorAll("textarea[data-k]").forEach(t => t.oninput = () => {
    const s = S[t.dataset.k] = S[t.dataset.k] || {}; s.note = t.value; save(); });
  prog();
}
document.getElementById("exp").onclick = () => {
  const out = ITEMS.map(x => ({key: x.key, auditor: S.__who || "", ...(S[x.key] || {})}));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], {type: "application/json"}));
  a.download = `audit_${(S.__who||"anon").replace(/\W+/g,"_")}.json`; a.click();
};
render();
</script></body></html>"""


def main():
    items = pick()
    with open(DATA / "audit_items.jsonl", "w") as f:
        for x in items:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    page_items = [{k: v for k, v in x.items() if not k.startswith("auto_")} for x in items]
    data = json.dumps(page_items, ensure_ascii=False).replace("</", "<\\/")
    out = ROOT / "review" / "audit.html"
    out.write_text(PAGE.replace("__DATA__", data))
    print("wrote", out, len(items), "responses")


if __name__ == "__main__":
    main()
