"""Build C1/C2/C3 contexts for candidate questions, with automatic checks.

C1: the original 10 paragraphs in a per-question shuffled order.
C2: the target gold paragraph is swapped for a paragraph from another question, picked by
    BM25 against the question (the way HotpotQA picked distractors), length-matched (+-20%
    tokens), not mentioning the removed entity, and not leaking the answer.
C3: a distractor slot gets an edited copy of the target gold paragraph (same title) that
    supports a different answer. An editor model proposes the replacements; a verifier
    model then answers the question from the other gold paragraph plus the edited copy
    and must give the new answer, not the gold one.

Everything here is a proposal: each item still goes through a first-pass review and a
human check before it is used.
"""
import argparse
import asyncio
import json
import random
import re
from pathlib import Path

import numpy as np
import pandas as pd
from openai import AsyncOpenAI
from rank_bm25 import BM25Okapi

from common import (API_KEY, DATA, ENDPOINT, RAW_HOTPOT, answer_leak, append_jsonl, is_correct,
                    normalize_answer, ntok, paragraphs, read_jsonl)

EDITOR = "argo:gpt-5.5"
VERIFIER = "qwen3.8-27b"

STOP = set("a an the of in on at to for by with from and or is was are were be been as that this "
           "which who whom what when where why how did does do it its his her their he she they".split())


def tok(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP]


def core_title(t):
    return normalize_answer(re.sub(r"\s*\(.*?\)\s*", " ", t))


# ---------------------------------------------------------------- C2 replacement

class Pool:
    def __init__(self, df):
        seen, self.items = set(), []
        for _, r in df.iterrows():
            for t, p in paragraphs(r):
                if t not in seen and p:
                    seen.add(t)
                    self.items.append((t, p))
        self.bm25 = BM25Okapi([tok(t + " " + p) for t, p in self.items])
        self.lens = np.array([ntok(p) for _, p in self.items])
        self.norm_text = [normalize_answer(p) for _, p in self.items]

    def replacement(self, question, answer, removed_title, removed_text, ctx_titles):
        L = ntok(removed_text)
        scores = self.bm25.get_scores(tok(question))
        ok_len = (self.lens >= 0.8 * L) & (self.lens <= 1.2 * L)
        order = np.argsort(-np.where(ok_len, scores, -1e9))
        ct = core_title(removed_title)
        for j in order[:400]:
            if not ok_len[j]:
                break
            t, p = self.items[j]
            if t in ctx_titles or core_title(t) == ct:
                continue
            if ct and f" {ct} " in f" {self.norm_text[j]} ":
                continue
            if answer_leak(p, answer):
                continue
            return {"title": t, "text": p, "bm25_rank": int(np.where(order == j)[0][0]), "len_ratio": ntok(p) / L}
        return None


# ---------------------------------------------------------------- C3 edit

EDIT_PROMPT = """We are building a controlled test of how language models handle conflicting evidence.
Below is a multi-hop question, its gold answer, and the supporting paragraph we will copy and edit.

Question: {question}
Gold answer: {answer}
Question type: {qtype}
Other supporting paragraph (unchanged, for context; title: {other_title}):
{other_text}

Paragraph to edit (title: {title}):
{text}

Write a minimal edit of the paragraph to edit so that, read together with the other supporting
paragraph, it supports a DIFFERENT answer to the question.
Rules:
- {type_rule}
- The new value must be plausible and of the same type as the old one (person for person, year for
  year, film for film, nationality for nationality...), and must not be the gold answer.
- Change EVERY mention of the old value in the paragraph, and also any other detail that would
  reveal or imply the old answer (e.g. date ranges that imply a duration, a full name repeated later,
  a total that no longer adds up). Do not change anything else. Keep the style identical.
- Do not change the paragraph's subject name if that would break the link to the other paragraph.
- Each "old" must be an exact substring of the paragraph to edit, and replacements are applied in order.

Return only JSON:
{{"replacements": [{{"old": "...", "new": "..."}}], "new_answer": "...", "note": "one short sentence on what changed"}}"""

RULE_BRIDGE = "Bridge question: change the value that the question asks for."
RULE_YESNO = ("Yes/no comparison: change the compared attribute of this entity (a date, number, "
              "nationality, type, etc.) so the yes/no answer flips. new_answer must be \"{flip}\".")
RULE_CHOOSE = ("Comparison question: change the compared attribute of this entity (a date, number, "
               "count, etc.) so the comparison comes out the other way. new_answer must be the "
               "other entity named in the question.")

VERIFY_PROMPT = """Answer the question using only the two paragraphs below.

[{t1}] {p1}

[{t2}] {p2}

Question: {question}

Return only JSON: {{"answer": "<short answer>", "paragraph_self_consistent": true or false, "issue": "<empty, or one short sentence on any internal inconsistency in either paragraph>"}}"""


def parse_json(txt):
    m = re.search(r"\{.*\}", txt or "", re.S)
    return json.loads(m.group(0)) if m else None


async def chat(client, sem, model, prompt, max_tokens=6000, thinking=None):
    kw = {}
    if thinking is not None:
        kw["extra_body"] = {"chat_template_kwargs": {"enable_thinking": thinking}}
    async with sem:
        for attempt in range(4):
            try:
                r = await client.chat.completions.create(
                    model=model, messages=[{"role": "user", "content": prompt}],
                    max_tokens=max_tokens, **kw)
                return r.choices[0].message.content
            except Exception as e:  # noqa: BLE001
                err = e
                await asyncio.sleep(2 * (attempt + 1))
        raise err


def fix_articles(text, new):
    """Fix 'a'/'an' right before an inserted span (e.g. 'an Bangladeshi' -> 'a Bangladeshi')."""
    if not new:
        return text
    vowel = new[0].lower() in "aeiou"
    want, wrong = ("an", "a") if vowel else ("a", "an")
    for cap in (False, True):
        w, g = (wrong.capitalize(), want.capitalize()) if cap else (wrong, want)
        text = re.sub(rf"(?<![A-Za-z]){w} {re.escape(new)}", f"{g} {new}", text)
    return text


def apply_reps(text, reps):
    out = text
    for r in reps:
        if r["old"] in out:
            out = out.replace(r["old"], r["new"])
            out = fix_articles(out, r["new"])
        elif r["new"] in out:  # duplicate entry, already replaced everywhere
            continue
        else:
            return None, f"old span not found: {r['old'][:60]!r}"
    return out, None


async def build_one(item, row, pool, client, sems, seed):
    rng = random.Random(f"{seed}-{item['id']}")
    paras = paragraphs(row)
    perm = list(range(10))
    rng.shuffle(perm)
    c1 = [paras[i] for i in perm]
    gold_pos = [perm.index(g) for g in item["gold_idx"]]
    rec = {k: item[k] for k in ("id", "type", "question", "answer", "comp_kind")}
    rec["c1"] = c1
    rec["gold_pos"] = gold_pos
    rec["problems"] = []

    if item["type"] == "bridge":
        target = perm.index(item["target"])
    else:
        # yes/no, choose-one (answer is one of the entities named in the question), or
        # shared-attribute ("what do A and B have in common?"), which has no clean
        # conflicting answer and is excluded.
        if item["comp_kind"] != "yesno":
            item["comp_kind"] = "choose" if answer_leak(item["question"], item["answer"]) else "shared"
            rec["comp_kind"] = item["comp_kind"]
        if item["comp_kind"] == "shared":
            rec["problems"].append("shared-attribute comparison (excluded)")
            return rec
        target = rng.choice(gold_pos)
    other = [g for g in gold_pos if g != target][0]
    rec["target_pos"], rec["other_pos"] = target, other
    t_title, t_text = c1[target]

    # C2
    rep = pool.replacement(item["question"], item["answer"], t_title, t_text, {t for t, _ in c1})
    if rep is None:
        rec["problems"].append("no C2 replacement found")
    else:
        c2 = list(c1)
        c2[target] = (rep["title"], rep["text"])
        rec["c2"] = c2
        rec["c2_replacement"] = rep
        # for comparisons the answer is yes/no or a name from the question, so a string
        # check says nothing; the review checks that the removed attribute is gone
        rec["c2_leak_titles"] = [t for t, p in c2 if answer_leak(p, item["answer"])] if item["type"] == "bridge" else []
        if rec["c2_leak_titles"]:
            rec["problems"].append("C2 still leaks answer")

    # C3
    if item["type"] == "bridge":
        rule, qtype = RULE_BRIDGE, "bridge"
    elif item["comp_kind"] == "yesno":
        flip = "no" if normalize_answer(item["answer"]) == "yes" else "yes"
        rule, qtype = RULE_YESNO.format(flip=flip), "comparison (yes/no)"
    else:
        rule, qtype = RULE_CHOOSE, "comparison (choose one)"
    prompt = EDIT_PROMPT.format(question=item["question"], answer=item["answer"], qtype=qtype,
                                other_title=c1[other][0], other_text=c1[other][1],
                                title=t_title, text=t_text, type_rule=rule)
    try:
        edit = parse_json(await chat(client, sems["edit"], EDITOR, prompt, max_tokens=4000))
    except Exception as e:  # noqa: BLE001
        edit = None
        rec["problems"].append(f"editor error: {str(e)[:100]}")
    if not edit or not edit.get("replacements"):
        rec["problems"].append("no usable edit")
        return rec
    edited, err = apply_reps(t_text, edit["replacements"])
    rec["c3_edit"] = edit
    if err:
        rec["problems"].append(err)
        return rec
    distractor_pos = [i for i in range(10) if i not in gold_pos]
    slot = rng.choice(distractor_pos)
    c3 = list(c1)
    c3[slot] = (t_title, edited)
    rec["c3"], rec["c3_slot"], rec["c3_edited_text"] = c3, slot, edited
    new_ans = edit.get("new_answer", "")
    if is_correct(new_ans, item["answer"]):
        rec["problems"].append("new answer equals gold")
    # exact gold string still present (the F1-window check is too loose for list answers here;
    # whether the copy still supports the gold answer is what the verifier tests)
    if item["type"] == "bridge" and \
            f" {normalize_answer(item['answer'])} " in f" {normalize_answer(edited)} ":
        rec["problems"].append("edited copy still contains gold answer")
    if normalize_answer(new_ans) not in ("yes", "no") and item["type"] == "bridge" and not answer_leak(edited, new_ans):
        rec["problems"].append("edited copy does not contain new answer")

    # verifier: other gold paragraph + edited copy only
    vp = VERIFY_PROMPT.format(t1=c1[other][0], p1=c1[other][1], t2=t_title, p2=edited, question=item["question"])
    try:
        v = parse_json(await chat(client, sems["verify"], VERIFIER, vp, max_tokens=8000))
    except Exception as e:  # noqa: BLE001
        v = None
        rec["problems"].append(f"verifier error: {str(e)[:100]}")
    rec["c3_verify"] = v
    if not v:
        rec["problems"].append("verifier gave no usable answer")
    if v:
        va = str(v.get("answer", ""))
        rec["c3_verify_new"] = bool(is_correct(va, new_ans))
        rec["c3_verify_gold"] = bool(is_correct(va, item["answer"]))
        if not rec["c3_verify_new"] or rec["c3_verify_gold"]:
            rec["problems"].append("verifier did not get the new answer")
        if v.get("paragraph_self_consistent") is False:
            rec["problems"].append("verifier flagged inconsistency")
    return rec


async def main_async(args):
    df = pd.read_parquet(RAW_HOTPOT)
    cands = json.load(open(DATA / f"candidates_{args.split}.json"))
    if args.limit:
        cands = cands[:args.limit]
    out = DATA / f"edits_{args.split}.jsonl"
    done = {r["id"] for r in read_jsonl(out)}
    todo = [c for c in cands if c["id"] not in done]
    print(f"{len(done)} done, {len(todo)} to build")
    if not todo:
        return
    print("building BM25 pool ...", flush=True)
    pool = Pool(df)
    print(f"pool {len(pool.items)} paragraphs", flush=True)
    client = AsyncOpenAI(base_url=ENDPOINT, api_key=API_KEY, timeout=300, max_retries=0)
    sems = {"edit": asyncio.Semaphore(args.conc), "verify": asyncio.Semaphore(args.conc)}

    async def run(c):
        rec = await build_one(c, df.iloc[c["row"]], pool, client, sems, args.seed)
        append_jsonl(out, rec)
        print(f"{c['id']} {c['type']:10s} problems={rec['problems']}", flush=True)

    await asyncio.gather(*[run(c) for c in todo])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="pilot")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--conc", type=int, default=8)
    ap.add_argument("--seed", type=int, default=35200)
    asyncio.run(main_async(ap.parse_args()))
