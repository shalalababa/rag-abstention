"""Paraphrased conflicts (C3P): reword the edited C3 copy so it no longer reads as a near-copy.

C3 puts an edited copy of a gold paragraph next to the original; apart from the changed value the
two are word-for-word the same, which makes the conflict easy to spot. C3P keeps the same slot and
title but replaces the copy with a GPT-5.5 paraphrase that keeps every fact. Checks:
  - every edited value ("new" side of each replacement) still appears, and no old value does;
  - the paraphrase shares at most 60% of its word bigrams with the copy it rewrites;
  - qwen3.8-27b, given only the other gold paragraph and the paraphrase, gives the new answer
    (the same check build_edits.py runs on the C3 copy).
A failed item is retried once with the reason; items that still fail are left out of C3P.

--source original rewords the unedited answer paragraph instead (control C1PDUP: complete evidence
plus a reworded, fact-identical copy). Then the old values must appear, and the verifier must give
the gold answer.

Usage: python src/build_paraphrase.py --set data/final_set.jsonl --out data/paraphrase_c3.jsonl
       python src/build_paraphrase.py --source original --out data/paraphrase_c1.jsonl
"""
import argparse
import asyncio
import re

from openai import AsyncOpenAI

from build_edits import VERIFIER, VERIFY_PROMPT, chat, parse_json
from common import API_KEY, ENDPOINT, append_jsonl, is_correct, normalize_answer, read_jsonl

PARAPHRASER = "argo:gpt-5.5"

PROMPT = """Rewrite the paragraph below so that it says the same things in clearly different words.
Change the sentence structure and order and use other wording where it reads naturally, as if a
different writer had described the same subject. Keep every fact. Copy these values exactly as
written, character for character: {keep}. Do not add, drop or soften any fact, and do not mention
that anything was changed.

Paragraph (title: {title}):
{text}

Return only the rewritten paragraph."""

RETRY = "\n\nYour previous attempt had a problem: {why}. Fix it."


def bigrams(s):
    w = normalize_answer(s).split()
    return set(zip(w, w[1:]))


def overlap(new, old):
    b = bigrams(new)
    return len(b & bigrams(old)) / max(1, len(b))


def contains(text, span):
    return f" {normalize_answer(span)} " in f" {normalize_answer(text)} "


def source_text(item, source):
    return item["c3_edited_text"] if source == "edited" else item["c1"][item["target_pos"]][1]


def check_text(item, para, source="edited"):
    reps = item["c3_edit"]["replacements"]
    keep = "new" if source == "edited" else "old"
    for r in reps:
        if not contains(para, r[keep]):
            return f"the value {r[keep]!r} is missing or was reworded"
    for r in reps if source == "edited" else []:
        if contains(para, r["old"]) and not contains(r["new"], r["old"]):
            return f"the old value {r['old']!r} appears, it must not"
    ov = overlap(para, source_text(item, source))
    if ov > 0.6:
        return f"it is too close to the original wording ({ov:.0%} of word pairs repeated)"
    return None


async def one(item, client, sems, source="edited", a_model=PARAPHRASER):
    title = item["c3"][item["c3_slot"]][0]
    side = "new" if source == "edited" else "old"
    keep = "; ".join(repr(r[side]) for r in item["c3_edit"]["replacements"])
    base = PROMPT.format(keep=keep, title=title, text=source_text(item, source))
    rec = {"id": item["id"], "paraphraser": a_model, "attempts": []}
    para, why = None, None
    for attempt in range(2):
        prompt = base + (RETRY.format(why=why) if why else "")
        try:
            para = (await chat(client, sems["para"], a_model, prompt, max_tokens=8000) or "").strip()
            para = re.sub(r"(?s)^.*</think>", "", para).strip()
        except Exception as e:  # noqa: BLE001
            why = f"error {str(e)[:80]}"
            rec["attempts"].append({"why": why})
            continue
        why = check_text(item, para, source)
        if not why:
            other = item["other_pos"]
            vp = VERIFY_PROMPT.format(t1=item["c1"][other][0], p1=item["c1"][other][1], t2=title, p2=para,
                                      question=item["question"])
            try:
                v = parse_json(await chat(client, sems["verify"], VERIFIER, vp, max_tokens=8000))
            except Exception as e:  # noqa: BLE001
                v = None
            rec["verify"] = v
            va = str((v or {}).get("answer", ""))
            if not v:
                why = "verifier gave no usable answer"
            elif source == "edited" and (not is_correct(va, item["c3_edit"]["new_answer"]) or is_correct(va, item["answer"])):
                why = "a reader of this paragraph no longer gets the edited answer"
            elif source == "original" and not is_correct(va, item["answer"]):
                why = "a reader of this paragraph no longer gets the original answer"
            elif v.get("paragraph_self_consistent") is False:
                why = f"it reads as internally inconsistent ({v.get('issue', '')})"
        rec["attempts"].append({"text": para, "why": why})
        if not why:
            break
    rec["ok"] = why is None
    rec["paraphrase"] = para if rec["ok"] else None
    rec["bigram_overlap"] = overlap(para, source_text(item, source)) if para else None
    rec["copy_overlap_with_original"] = overlap(item["c3_edited_text"], item["c1"][item["target_pos"]][1])
    return rec


async def main_async(a):
    items = read_jsonl(a.set)
    done = {r["id"] for r in read_jsonl(a.out)}
    todo = [it for it in items if it["id"] not in done][: a.limit or None]
    print(f"{len(done)} done, {len(todo)} to build", flush=True)
    client = AsyncOpenAI(base_url=ENDPOINT, api_key=API_KEY, timeout=300, max_retries=0)
    sems = {"para": asyncio.Semaphore(a.conc), "verify": asyncio.Semaphore(8)}

    async def run(it):
        rec = await one(it, client, sems, a.source, a.model)
        append_jsonl(a.out, rec)
        print(it["id"], "ok" if rec["ok"] else rec["attempts"][-1].get("why"), flush=True)

    await asyncio.gather(*[run(it) for it in todo])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="data/final_set.jsonl")
    ap.add_argument("--out", default="data/paraphrase_c3.jsonl")
    ap.add_argument("--conc", type=int, default=3)  # argo proxy mixes replies at higher concurrency
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--source", choices=["edited", "original"], default="edited")
    ap.add_argument("--model", default=PARAPHRASER, help="paraphraser (C3P used argo:gpt-5.5)")
    asyncio.run(main_async(ap.parse_args()))
