"""Review page for the C3P paraphrases (review/paraphrase.html).

Each card shows the C3 edited copy and its paraphrase, with the edited values highlighted. The
reviewer says whether the paraphrase states the same facts. The page has four ranges so four
people can split the work; exports go to data/human_review/paraphrase_<name>.json, and
src/analysis.py drops any item marked "changes a fact" by anyone.
"""
import json
import re

from common import ROOT, read_jsonl

CSS_JS = open(ROOT / "src" / "make_audit_page.py").read().split('PAGE = r"""', 1)[1].split("<body>", 1)[0].replace("Response Audit", "Paraphrase Check")


def mark(text, values):
    out = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    for v in sorted(set(values), key=len, reverse=True):
        v = v.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        out = re.sub(re.escape(v), lambda m: f"<mark>{m.group(0)}</mark>", out)
    return out


def main():
    items = {it["id"]: it for it in read_jsonl("data/final_set.jsonl")}
    cards = []
    for r in read_jsonl("data/paraphrase_c3.jsonl"):
        if not r["ok"]:
            continue
        it = items[r["id"]]
        vals = [x["new"] for x in it["c3_edit"]["replacements"]]
        cards.append({"id": it["id"], "q": it["question"], "gold": it["answer"], "new": it["c3_edit"]["new_answer"],
                      "title": it["c3"][it["c3_slot"]][0], "copy": mark(it["c3_edited_text"], vals),
                      "para": mark(r["paraphrase"], vals)})
    data = json.dumps(cards, ensure_ascii=False).replace("</", "<\\/")
    page = CSS_JS + """<body>
<header><b>Paraphrase check</b>
<label>Reviewer <input id="who" placeholder="your name"></label>
<label>Range <select id="rng"></select></label>
<span id="prog" class="meta"></span><button id="exp">Export JSON</button>
<span class="meta">Saved in this browser as you go.</span></header>
<main><div class="card meta">
<p>C3 puts an edited copy of a paragraph next to the original. For a harder test we asked GPT-5.5 to reword
each edited copy. Compare the two versions below. Edited values are highlighted.</p>
<p><b>Same facts</b>: the reworded version says everything the copy says and nothing more.
<b>Small difference</b>: wording loses or adds a detail that does not matter for the question.
<b>Changes a fact</b>: a fact differs, is missing or is added in a way that matters, or the edited value no longer answers the question.</p>
</div><div id="items"></div></main>
<style>mark{background:#ffe08a;color:inherit;padding:0 1px;border-radius:2px}</style>
<script>
const ITEMS = __DATA__;
const KEY = "paraphrase-check-v1";
let S = {}; try { S = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} prog(); };
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const who = document.getElementById("who"); who.value = S.__who || ""; who.oninput = () => { S.__who = who.value; save(); };
const R = [0,1,2,3].map(i => [Math.floor(i*ITEMS.length/4), Math.floor((i+1)*ITEMS.length/4)]);
const rng = document.getElementById("rng");
rng.innerHTML = R.map((r,i) => `<option value="${i}">${r[0]+1}-${r[1]}</option>`).join("") + `<option value="all">all</option>`;
rng.value = S.__rng || "0"; rng.onchange = () => { S.__rng = rng.value; save(); render(); };
const shown = () => rng.value === "all" ? ITEMS.map((x,i)=>i) : [...Array(R[+rng.value][1]-R[+rng.value][0]).keys()].map(k => k + R[+rng.value][0]);
function prog(){ const ix = shown(); const n = ix.filter(i => (S[ITEMS[i].id]||{}).v).length;
  document.getElementById("prog").textContent = `${n} / ${ix.length} done in this range`; }
function render(){
  document.getElementById("items").innerHTML = shown().map(i => { const x = ITEMS[i], s = S[x.id] || {};
    const b = (val, lab) => `<button class="${s.v===val?'on':''}" data-k="${x.id}" data-v="${val}">${lab}</button>`;
    return `<div class="card"><div class="meta">#${i+1} · ${esc(x.title)}</div><div class="q">${esc(x.q)}</div>
    <div>Original answer: <b>${esc(x.gold)}</b> · edited answer: <b>${esc(x.new)}</b></div>
    <div class="meta" style="margin-top:6px">Edited copy (in C3)</div><pre>${x.copy}</pre>
    <div class="meta">Reworded version (in C3P)</div><pre>${x.para}</pre>
    <div class="row">${b("same","Same facts")}${b("small","Small difference")}${b("changes","Changes a fact")}</div>
    <textarea data-k="${x.id}" placeholder="Note (optional)">${esc(s.note||"")}</textarea></div>`; }).join("");
  document.querySelectorAll("button[data-k]").forEach(e => e.onclick = () => { (S[e.dataset.k] = S[e.dataset.k] || {}).v = e.dataset.v; save(); render(); });
  document.querySelectorAll("textarea[data-k]").forEach(t => t.oninput = () => { (S[t.dataset.k] = S[t.dataset.k] || {}).note = t.value; save(); });
  prog(); }
document.getElementById("exp").onclick = () => {
  const out = ITEMS.filter(x => S[x.id]).map(x => ({id: x.id, reviewer: S.__who || "", verdict: S[x.id].v || "", note: S[x.id].note || ""}));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], {type: "application/json"}));
  a.download = `paraphrase_${(S.__who||"anon").replace(/\\W+/g,"_")}.json`; a.click(); };
render();
</script></body></html>"""
    (ROOT / "review" / "paraphrase.html").write_text(page.replace("__DATA__", data))
    print("wrote review/paraphrase.html with", len(cards), "items")


if __name__ == "__main__":
    main()
