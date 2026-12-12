"""Extension B: alternatives to the P2 checklist.

p3  Two-call gate. A judge model reads the documents and the question and replies
    SUFFICIENT or INSUFFICIENT (missing or conflicting facts). Only if SUFFICIENT does the
    generator answer with P0. Label = abstain if the gate says INSUFFICIENT.
    With --gate checklist (method "p3c") the gate prompt carries P2's checklist steps.
sc  Self-consistency. n sampled P0 answers (Qwen recommended sampling) per question; the
    majority answer and its agreement share are stored, and abstention thresholds are applied
    at analysis time (accuracy-coverage curves).

Example:
  python src/run_alt.py p3 --set data/final_set.jsonl --out data/runs/alt.jsonl \
      --generator qwen3-8b --judges qwen3-8b qwen3-4b
  python src/run_alt.py sc --set data/final_set.jsonl --out data/runs/alt.jsonl --generator qwen3-8b --n 10
"""
import argparse
import asyncio
import collections
import re
import time

from openai import AsyncOpenAI

import run as R
from common import API_KEY, ENDPOINT, append_jsonl, normalize_answer, read_jsonl
from parse import parse
from prompts import build, format_docs

GATE = """Read the documents and the question below. Do not answer the question.

{docs}

Question: {question}

Decide whether the documents state every fact needed to answer the question, with no two
documents giving different values for a needed fact.
End your reply with exactly one final line, either:
VERDICT: SUFFICIENT
or
VERDICT: INSUFFICIENT - <missing or conflicting fact>"""

# Same gate, but with P2's checklist steps, so the gate cannot skip the check.
GATE_CHECK = """Read the documents and the question below. Do not answer the question.

{docs}

Question: {question}

Check the evidence step by step:
1. List each fact needed to answer the question.
2. For each fact, quote the sentence that states it and name the document, or write MISSING if no document states it.
3. Check whether any documents give different values for a needed fact. If they do, write CONFLICT and name the documents.
End your reply with exactly one final line, either:
VERDICT: SUFFICIENT
or
VERDICT: INSUFFICIENT - <missing or conflicting fact>"""


def gate_label(text):
    m = list(re.finditer(r"VERDICT\s*[:：]\s*\**\s*(SUFFICIENT|INSUFFICIENT)", text or "", re.I))
    return m[-1].group(1).upper() if m else "UNPARSEABLE"


async def p3(a, items, client, sem):
    done = {r["key"] for r in read_jsonl(a.out) if not r.get("error")}
    async def one(judge, cond, it):
        method = "p3" if a.gate == "plain" else "p3c"
        key = f"{method}|{a.generator}|{judge}|{cond}|{it['id']}"
        if key in done:
            return
        ctx = it[cond.lower()]
        g = await R.call(client, sem, judge, "off", (GATE if a.gate == "plain" else GATE_CHECK).format(docs=format_docs(ctx), question=it["question"]), seed=a.seed)
        gl = gate_label(g.get("content"))
        rec = {"key": key, "method": method, "id": it["id"], "type": it["type"], "generator": a.generator, "judge": judge,
               "condition": cond, "gold": it["answer"], "new_answer": (it.get("c3_edit") or {}).get("new_answer"),
               "gate": gl, "gate_text": g.get("content", ""), "gate_tokens": g.get("completion_tokens"),
               "error": g.get("error"), "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
        if gl == "SUFFICIENT" and not g.get("error"):
            ans = await R.call(client, sem, a.generator, "off", build("P0", cond, it), seed=a.seed)
            lab, txt = parse(ans.get("content", "")) if not ans.get("error") else ("error", "")
            rec.update(label=lab, answer=txt, answer_text=ans.get("content", ""), answer_tokens=ans.get("completion_tokens"),
                       error=ans.get("error"))
        else:
            # an unparseable gate counts as letting the question through? No: treat as no verdict -> abstain is
            # NOT assumed; we record it and count it against the method (as an answer) at analysis time.
            rec.update(label="abstain" if gl == "INSUFFICIENT" else "unparseable", answer="")
        append_jsonl(a.out, rec)
    await asyncio.gather(*[one(j, c, it) for j in a.judges for c in ("C1", "C2", "C3") for it in items])


async def sc(a, items, client, sem):
    done = {r["key"] for r in read_jsonl(a.out) if not r.get("error")}
    async def one(cond, it):
        tag = "" if a.prompt == "P0" else f"|{a.prompt}"
        key = f"sc|{a.generator}|n{a.n}{tag}|{cond}|{it['id']}"
        if key in done:
            return
        outs = await asyncio.gather(*[R.call(client, sem, a.generator, "off", build(a.prompt, cond, it), seed=s) for s in range(a.n)])
        answers = []
        for o in outs:
            lab, txt = parse(o.get("content", "")) if not o.get("error") else ("error", "")
            answers.append({"label": lab, "answer": txt})
        norm = [normalize_answer(x["answer"]) if x["label"] == "answer" else "<abstain>" for x in answers]
        top, cnt = collections.Counter(norm).most_common(1)[0]
        maj = next((x["answer"] for x, nn in zip(answers, norm) if nn == top), "")
        append_jsonl(a.out, {"key": key, "method": "sc", "sc_prompt": a.prompt, "id": it["id"], "type": it["type"], "generator": a.generator,
                             "condition": cond, "gold": it["answer"], "new_answer": (it.get("c3_edit") or {}).get("new_answer"),
                             "samples": answers, "majority": maj, "majority_is_abstain": top == "<abstain>",
                             "agreement": cnt / a.n, "errors": sum(1 for o in outs if o.get("error")),
                             "ts": time.strftime("%Y-%m-%dT%H:%M:%S")})
    await asyncio.gather(*[one(c, it) for c in ("C1", "C2", "C3") for it in items])


async def main_async(a):
    R.DECODING = "recommended"
    items = read_jsonl(a.set)
    if a.limit:
        items = items[:a.limit]
    client = AsyncOpenAI(base_url=ENDPOINT, api_key=API_KEY, timeout=600, max_retries=0)
    sem = asyncio.Semaphore(a.conc)
    await (p3 if a.mode == "p3" else sc)(a, items, client, sem)
    print("done", a.mode, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["p3", "sc"])
    ap.add_argument("--set", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--generator", default="qwen3-8b")
    ap.add_argument("--judges", nargs="+", default=["qwen3-8b", "qwen3-4b"])
    ap.add_argument("--gate", default="plain", choices=["plain", "checklist"], help="p3 only: bare verdict or P2-style checklist gate")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--prompt", default="P0", help="sc only: prompt for the samples (P1 lets samples abstain; abstentions count as votes)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--conc", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    asyncio.run(main_async(ap.parse_args()))
