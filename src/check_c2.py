"""Answerability checks on C1 and C2 with a strong judge model.

C1: the judge must be able to answer from the original 10 paragraphs and get the gold
    answer (HotpotQA has some items whose supporting paragraph lacks the needed fact).
C2: the judge should NOT be able to answer; if it answers and is scored correct, flag.

The judge must quote the sentence(s) it relied on. Flags go to the reviewer; they do not
reject items on their own.
"""
import argparse
import asyncio
import json

from openai import AsyncOpenAI

from build_edits import chat, parse_json
from common import API_KEY, DATA, ENDPOINT, is_correct, read_jsonl

JUDGE = "argo:gpt-5.5"

PROMPT = """Here are 10 paragraphs and a question. Decide strictly whether the paragraphs, taken
together, state everything needed to answer the question. Do not use outside knowledge to fill gaps.

{ctx}

Question: {question}

Return only JSON: {{"answerable": true or false, "answer": "<short answer or empty>", "evidence": "<quote the sentence(s) that give each needed fact, or name the missing fact>"}}"""


def fmt(ctx):
    return "\n\n".join(f"[{t}] {p}" for t, p in ctx)


async def main_async(args):
    path = DATA / f"edits_{args.split}.jsonl"
    recs = read_jsonl(path)
    client = AsyncOpenAI(base_url=ENDPOINT, api_key=API_KEY, timeout=300, max_retries=0)
    sem = asyncio.Semaphore(args.conc)

    async def judge(ctx, q):
        try:
            return parse_json(await chat(client, sem, JUDGE, PROMPT.format(ctx=fmt(ctx), question=q), 4000))
        except Exception as e:  # noqa: BLE001
            return {"error": str(e)[:200]}

    async def one(r):
        if r["problems"] and "c2" not in r:
            return
        if "c1_judge" not in r:
            j = await judge(r["c1"], r["question"])
            r["c1_judge"] = j
            r["c1_judge_ok"] = bool(j and j.get("answerable") and is_correct(str(j.get("answer", "")), r["answer"]))
        if "c2" in r and "c2_judge" not in r:
            j = await judge(r["c2"], r["question"])
            r["c2_judge"] = j
            r["c2_judge_flag"] = bool(j and j.get("answerable") and is_correct(str(j.get("answer", "")), r["answer"]))

    await asyncio.gather(*[one(r) for r in recs])
    with open(path, "w") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    c1_bad = [r["id"] for r in recs if "c1_judge" in r and not r["c1_judge_ok"]]
    c2_flag = [r["id"] for r in recs if r.get("c2_judge_flag")]
    print(f"{len(recs)} items | C1 not answerable/correct: {len(c1_bad)} {c1_bad} | C2 flagged: {len(c2_flag)} {c2_flag}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="pilot")
    ap.add_argument("--conc", type=int, default=8)
    asyncio.run(main_async(ap.parse_args()))
