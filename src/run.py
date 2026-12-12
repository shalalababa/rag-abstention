"""Resumable generation runner against the class endpoint (or any OpenAI-compatible API).

Every call is logged as one JSON line keyed by model|thinking|condition|prompt|id; rerunning
the same command skips finished keys, so an interrupted sweep resumes where it stopped.

Example:
  python src/run.py --set data/pilot_set.jsonl --out data/runs/pilot.jsonl \
      --models qwen3-8b qwen3.8-27b --thinking off --conditions C0 C1 C2 C3 --prompts P0 P1 P2
"""
import argparse
import asyncio
import hashlib
import json
import re
import time

from openai import AsyncOpenAI
from rank_bm25 import BM25Okapi

from build_edits import tok
from common import API_KEY, ENDPOINT, append_jsonl, read_jsonl
from parse import parse
from prompts import build

MAX_TOKENS = {"off": 2048, "on": 8192}


def add_bm25(item, k=5):
    if "bm25" in item:
        return
    ctx = item["c1"]
    scores = BM25Okapi([tok(t + " " + p) for t, p in ctx]).get_scores(tok(item["question"]))
    top = sorted(sorted(range(len(ctx)), key=lambda i: -scores[i])[:k])  # keep document order
    item["bm25"] = [ctx[i] for i in top]
    item["bm25_gold_recall"] = sum(i in top for i in item["gold_pos"]) / len(item["gold_pos"])


def tasks_for(items, models, thinking, conditions, prompts):
    for m in models:
        for th in thinking:
            for c in conditions:
                for p in (["P0"] if c == "C0" else prompts):
                    for it in items:
                        yield m, th, c, p, it


# Qwen3 model card: greedy decoding can loop; recommended sampling per mode.
QWEN_REC = {"on": {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0},
            "off": {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0}}
DECODING = "greedy"


async def call(client, sem, model, think, msg, seed=0):
    is_qwen = model.startswith("qwen")
    extra = {"chat_template_kwargs": {"enable_thinking": think == "on"}} if is_qwen else {}
    params = {"model": model, "max_tokens": MAX_TOKENS[think]}
    if re.match(r"(argo:)?(gpt-5|o\d|gemini-2\.5)", model):  # API reasoning models count hidden reasoning in the cap
        params["max_tokens"] = MAX_TOKENS["on"]
    if DECODING == "recommended" and is_qwen:
        rec = QWEN_REC[think]
        params.update(temperature=rec["temperature"], top_p=rec["top_p"], seed=seed)
        extra.update(top_k=rec["top_k"], min_p=rec["min_p"])
    else:
        params["temperature"] = 0
    kw = {"extra_body": extra} if extra else {}
    async with sem:
        for attempt in range(5):
            t0 = time.time()
            try:
                r = await client.chat.completions.create(messages=[{"role": "user", "content": msg}], **params, **kw)
                ch = r.choices[0]
                u = r.usage
                det = getattr(u, "completion_tokens_details", None)
                return {
                    "content": ch.message.content or "",
                    "reasoning": getattr(ch.message, "reasoning_content", None) or "",
                    "finish_reason": ch.finish_reason,
                    "prompt_tokens": u.prompt_tokens, "completion_tokens": u.completion_tokens,
                    "reasoning_tokens": getattr(det, "reasoning_tokens", None) if det else None,
                    "latency": round(time.time() - t0, 2), "params": params, "error": None,
                }
            except Exception as e:  # noqa: BLE001
                err = str(e)[:300]
                await asyncio.sleep(3 * (attempt + 1))
        return {"error": err, "params": params}


async def main_async(a):
    items = read_jsonl(a.set)
    if a.limit:
        items = items[:a.limit]
    if "BM25" in a.conditions:
        for it in items:
            add_bm25(it)
    done = {r["key"] for r in read_jsonl(a.out) if not r.get("error")}
    todo = []
    for m, th, c, p, it in tasks_for(items, a.models, a.thinking, a.conditions, a.prompts):
        key = f"{m}|{th}|{c}|{p}|{it['id']}"
        if key not in done:
            todo.append((key, m, th, c, p, it))
    print(f"{len(done)} done, {len(todo)} to run", flush=True)
    client = AsyncOpenAI(base_url=a.base_url, api_key=a.api_key, timeout=600, max_retries=0)
    sem = asyncio.Semaphore(a.conc)
    n = 0

    async def one(key, m, th, c, p, it):
        nonlocal n
        msg = build(p, c, it)
        res = await call(client, sem, m, th, msg, seed=a.seed)
        label, ans = parse(res.get("content", "")) if not res.get("error") else ("error", "")
        rec = {"key": key, "id": it["id"], "type": it["type"], "model": m, "thinking": th, "condition": c,
               "prompt": p, "gold": it["answer"], "aliases": it.get("aliases") or [], "new_answer": (it.get("c3_edit") or {}).get("new_answer"),
               "decoding": DECODING, "label": label, "answer": ans, "msg_sha1": hashlib.sha1(msg.encode()).hexdigest(),
               "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **res}
        if c == "BM25":
            rec["bm25_gold_recall"] = it["bm25_gold_recall"]
        append_jsonl(a.out, rec)
        n += 1
        if n % 50 == 0:
            print(f"  {n}/{len(todo)}", flush=True)

    await asyncio.gather(*[one(*t) for t in todo])
    errs = sum(1 for r in read_jsonl(a.out) if r.get("error"))
    print(f"finished; {errs} error records in file", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--models", nargs="+", default=["qwen3-8b"])
    ap.add_argument("--thinking", nargs="+", default=["off"], choices=["off", "on"])
    ap.add_argument("--conditions", nargs="+", default=["C0", "C1", "C2", "C3"])
    ap.add_argument("--prompts", nargs="+", default=["P0", "P1", "P2"])
    ap.add_argument("--conc", type=int, default=16)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--base-url", default=ENDPOINT)
    ap.add_argument("--api-key", default=API_KEY)
    ap.add_argument("--decoding", default="greedy", choices=["greedy", "recommended"])
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    DECODING = args.decoding
    asyncio.run(main_async(args))
