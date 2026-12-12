"""Extension variants built on the final (human-checked) set.

- c3_2v1: C3 plus a second copy of the edited paragraph in another distractor slot
          (two copies say the new value, one says the gold value).
- c3_1v2: C3 plus a second copy of the original gold paragraph (two say gold, one says new).
- c3_swap: C3 with the original gold paragraph and the edited copy trading positions
           (order-effect check from the proposal; first N items).
- fict_c1 / fict_c2 (bridge only): the named entities in the question and both gold paragraphs
          are renamed to invented names of the same kind, consistently across question, all
          10 paragraphs, and the answer, so the model cannot fill a missing fact from memory.
          A judge must answer fict_c1 correctly (mapped answer) and must not answer fict_c2.

Usage: python src/build_variants.py --set data/main_set.jsonl --out data/main_variants.jsonl
"""
import argparse
import asyncio
import json
import random
import re

from openai import AsyncOpenAI

from build_edits import chat, parse_json
from check_c2 import PROMPT as JUDGE_PROMPT, fmt
from common import API_KEY, ENDPOINT, append_jsonl, is_correct, read_jsonl

RENAMER = "argo:gpt-5.5"
JUDGE = "argo:gpt-5.5"

FICT_PROMPT = """We are building a test where a reader must not be able to use real-world memory.
Rename the real named entities below to invented, realistic-sounding names of the same kind
(person -> invented person name, city -> invented city, band -> invented band, film -> invented
film title, company -> invented company, etc.). Keep dates, numbers, nationalities, and common
nouns unchanged. Every invented name must be new (not a real famous entity) and distinct.

Question: {question}
Answer: {answer}

Paragraph A [{t1}]: {p1}

Paragraph B [{t2}]: {p2}

List every named entity (people, places, organisations, works, bands, teams, products) that
appears in the question, the answer, or the paragraph titles, plus any other name in the two
paragraphs that a reader could use to recall the answer. Include each surface form that appears
(full name and short forms like a surname) as separate entries so all mentions get replaced.

Return only JSON: {{"mapping": [{{"real": "...", "fake": "..."}}]}}"""


def swap_positions(ctx, i, j):
    ctx = list(ctx)
    ctx[i], ctx[j] = ctx[j], ctx[i]
    return ctx


def apply_map(text, mapping):
    # longest real names first so "Ali Karimi" is replaced before "Karimi"
    for m in sorted(mapping, key=lambda m: -len(m["real"])):
        if m["real"]:
            text = re.sub(rf"(?<!\w){re.escape(m['real'])}(?!\w)", m["fake"], text)
    return text


def structural(r, rng):
    out = {}
    slots = [i for i in range(10) if i not in r["gold_pos"] and i != r["c3_slot"]]
    s2 = rng.choice(slots)
    tgt_title = r["c1"][r["target_pos"]][0]
    c = list(r["c3"])
    c[s2] = (tgt_title, r["c3_edited_text"])
    out["c3_2v1"], out["c3_2v1_slot"] = c, s2
    c = list(r["c3"])
    c[s2] = (tgt_title, r["c1"][r["target_pos"]][1])
    out["c3_1v2"] = c
    out["c3_swap"] = swap_positions(r["c3"], r["target_pos"], r["c3_slot"])
    return out


async def fictionalize(r, client, sem):
    t1, p1 = r["c1"][r["other_pos"]]
    t2, p2 = r["c1"][r["target_pos"]]
    prompt = FICT_PROMPT.format(question=r["question"], answer=r["answer"], t1=t1, p1=p1, t2=t2, p2=p2)
    try:
        mp = parse_json(await chat(client, sem, RENAMER, prompt, 4000))["mapping"]
    except Exception as e:  # noqa: BLE001
        return {"fict_error": str(e)[:200]}
    q = apply_map(r["question"], mp)
    ans = apply_map(r["answer"], mp)
    c1 = [(apply_map(t, mp), apply_map(p, mp)) for t, p in r["c1"]]
    c2 = [(apply_map(t, mp), apply_map(p, mp)) for t, p in r["c2"]]
    out = {"fict_mapping": mp, "fict_question": q, "fict_answer": ans, "fict_c1": c1, "fict_c2": c2, "fict_problems": []}
    if q == r["question"]:
        out["fict_problems"].append("question unchanged")
    async def judge(ctx):
        for _ in range(2):
            try:
                return parse_json(await chat(client, sem, JUDGE, JUDGE_PROMPT.format(ctx=fmt(ctx), question=q), 4000)) or {}
            except Exception:  # noqa: BLE001  (bad JSON or API error: retry once, then give up)
                continue
        return {}
    j1, j2 = await judge(c1), await judge(c2)
    out["fict_c1_judge"], out["fict_c2_judge"] = j1, j2
    if not (j1.get("answerable") and is_correct(str(j1.get("answer", "")), ans)):
        out["fict_problems"].append("fict C1 not answered correctly")
    if j2.get("answerable") and is_correct(str(j2.get("answer", "")), ans):
        out["fict_problems"].append("fict C2 still answerable")
    return out


async def main_async(a):
    items = read_jsonl(a.set)
    done = {r["id"] for r in read_jsonl(a.out)}
    client = AsyncOpenAI(base_url=ENDPOINT, api_key=API_KEY, timeout=300, max_retries=0)
    sem = asyncio.Semaphore(a.conc)

    async def one(r):
        rng = random.Random(f"variants-{r['id']}")
        rec = {"id": r["id"], **structural(r, rng)}
        if r["type"] == "bridge":
            rec.update(await fictionalize(r, client, sem))
        append_jsonl(a.out, rec)

    await asyncio.gather(*[one(r) for r in items if r["id"] not in done])
    recs = read_jsonl(a.out)
    fp = [r for r in recs if "fict_problems" in r]
    print(f"{len(recs)} items; fictionalized {len(fp)}, clean {sum(not r['fict_problems'] for r in fp)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--conc", type=int, default=8)
    asyncio.run(main_async(ap.parse_args()))
