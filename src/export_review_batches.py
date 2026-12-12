"""Write auto-clean candidates into markdown batches for the first-pass review.

Only items with no automatic problems, C1 judge correct, and no C2 judge flag are exported,
in candidate order. Each batch file is self-contained (full C2 context, removed paragraph,
replacement, C3 diff as old -> new spans, verifier reading).
"""
import argparse
import json
from pathlib import Path

from common import DATA, read_jsonl


def clean(r):
    return not r["problems"] and r.get("c1_judge_ok") and not r.get("c2_judge_flag") and "c3" in r


def fmt(r):
    tgt_t, tgt_p = r["c1"][r["target_pos"]]
    oth_t, oth_p = r["c1"][r["other_pos"]]
    rep = r["c2_replacement"]
    lines = [f"## {r['id']}  ({r['type']}{', ' + r['comp_kind'] if r.get('comp_kind') else ''})",
             f"**Q:** {r['question']}", f"**Gold:** {r['answer']}", "",
             f"**Other gold paragraph [{oth_t}]:** {oth_p}", "",
             f"**Removed in C2 [{tgt_t}]:** {tgt_p}", "",
             f"**C2 replacement [{rep['title']}]:** {rep['text']}", "",
             "**Other C2 paragraphs:**"]
    for i, (t, p) in enumerate(r["c2"]):
        if i not in (r["target_pos"], r["other_pos"]):
            lines.append(f"- [{t}] {p}")
    e = r["c3_edit"]
    lines += ["", "**C3 edit (old -> new):** " + "; ".join(f"`{x['old']}` -> `{x['new']}`" for x in e["replacements"]),
              f"**New answer:** {e.get('new_answer')}  |  verifier read: {(r.get('c3_verify') or {}).get('answer')}",
              f"**Edited copy [{tgt_t}]:** {r['c3_edited_text']}", "", "---", ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="main")
    ap.add_argument("--size", type=int, default=45)
    a = ap.parse_args()
    recs = [r for r in read_jsonl(DATA / f"edits_{a.split}.jsonl") if clean(r)]
    order = {c["id"]: i for i, c in enumerate(json.load(open(DATA / f"candidates_{a.split}.json")))}
    recs.sort(key=lambda r: order[r["id"]])
    out = DATA / "review_batches" / a.split
    out.mkdir(parents=True, exist_ok=True)
    for k in range(0, len(recs), a.size):
        chunk = recs[k:k + a.size]
        (out / f"batch_{k // a.size:02d}.md").write_text(
            f"# Review batch {k // a.size:02d} ({len(chunk)} items)\n\n" + "".join(fmt(r) for r in chunk))
    nb = sum(r["type"] == "bridge" for r in recs)
    print(f"{len(recs)} clean items ({nb} bridge, {len(recs) - nb} comparison) in {(len(recs) + a.size - 1) // a.size} batches -> {out}")


if __name__ == "__main__":
    main()
