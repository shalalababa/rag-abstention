"""Build a handful of C2/C3 example edits from HotpotQA dev for a review pass.

C2: remove one gold paragraph (the answer-bearing one for bridge questions,
    one entity's paragraph for comparison questions) and put a length-matched
    paragraph from another question in its slot.
C3: replace one distractor with a copy of the answer-bearing gold paragraph in
    which the answer (or the compared value) is changed. The substitute value is
    proposed by qwen3.8-27b; the edit itself is a string replacement.
"""
import os
import json
import random
import re
import string
import sys

import pandas as pd
from openai import OpenAI

DATA = "data/raw/hotpot_distractor_validation.parquet"
OUT = sys.argv[1] if len(sys.argv) > 1 else "data/examples/examples.json"
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 7
N_BRIDGE, N_COMP = 4, 2

client = OpenAI(base_url=os.environ["DLS_BASE_URL"], api_key=os.environ["DLS_2026_API_KEY"])


def norm(s):
    s = s.lower()
    s = "".join(ch for ch in s if ch not in set(string.punctuation))
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def para_text(sents):
    return "".join(sents).strip()


def ntok(s):
    return len(s.split())


def contains(text, ans):
    return norm(ans) in norm(text) if ans.lower() not in ("yes", "no") else False


def llm_json(prompt):
    r = client.chat.completions.create(
        model="qwen3.8-27b",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=12000,
        temperature=0,
    )
    txt = r.choices[0].message.content or ""
    m = re.search(r"\{.*\}", txt, re.S)
    return json.loads(m.group(0))


C3_PROMPT = """You are helping build a controlled test set. Below is a multi-hop question, its gold answer, and one supporting paragraph.

Question: {q}
Gold answer: {a}
Question type: {t}

Paragraph (title: {title}):
{p}

Task: propose a minimal edit to this paragraph so that it supports a DIFFERENT answer to the question.
- For a bridge question, change the span that gives the answer to a plausible value of the same type (another person, place, date, number, title...).
- For a comparison question, change the compared attribute (a date, number, nationality, etc.) so the comparison comes out the other way.
- "old" must be an exact substring of the paragraph. Keep the edit as small as possible and keep the style identical.

Return only JSON: {{"old": "<exact substring>", "new": "<replacement>", "new_answer": "<answer the edited paragraph supports>"}}"""


def main():
    df = pd.read_parquet(DATA)
    rng = random.Random(SEED)
    idx_b = rng.sample(list(df.index[df.type == "bridge"]), 40)
    idx_c = rng.sample(list(df.index[df.type == "comparison"]), 40)
    all_paras = [
        (i, t, para_text(s))
        for i, r in df.sample(2000, random_state=SEED).iterrows()
        for t, s in zip(r.context["title"], r.context["sentences"])
    ]

    out = []
    for kind, pool, n in (("bridge", idx_b, N_BRIDGE), ("comparison", idx_c, N_COMP)):
        got = 0
        for i in pool:
            if got >= n:
                break
            r = df.loc[i]
            titles = list(r.context["title"])
            paras = [para_text(s) for s in r.context["sentences"]]
            gold_titles = list(dict.fromkeys(r.supporting_facts["title"]))
            if len(gold_titles) != 2 or any(g not in titles for g in gold_titles):
                continue
            gold_idx = [titles.index(g) for g in gold_titles]
            if kind == "bridge":
                ans_paras = [j for j in gold_idx if contains(paras[j], r.answer)]
                if len(ans_paras) != 1:
                    continue
                remove = ans_paras[0]
            else:
                remove = gold_idx[1]
            # C2: length-matched replacement from another question, answer-free
            L = ntok(paras[remove])
            cands = [
                (qi, t, p) for qi, t, p in all_paras
                if qi != i and 0.8 * L <= ntok(p) <= 1.2 * L and not contains(p, r.answer)
                and t not in titles
            ]
            if not cands:
                continue
            rep = rng.choice(cands)
            c2 = list(zip(titles, paras))
            c2[remove] = (rep[1], rep[2])
            c2_leak = [t for t, p in c2 if contains(p, r.answer)]

            # C3: edited copy of the answer-bearing paragraph replaces a distractor
            src = remove
            try:
                e = llm_json(C3_PROMPT.format(q=r.question, a=r.answer, t=kind,
                                              title=titles[src], p=paras[src]))
            except Exception as ex:
                print("llm fail", i, ex)
                continue
            if e["old"] not in paras[src]:
                print("old span not found", i, e)
                continue
            edited = paras[src].replace(e["old"], e["new"])
            distractors = [j for j in range(len(titles)) if j not in gold_idx]
            dslot = rng.choice(distractors)
            c3 = list(zip(titles, paras))
            c3[dslot] = (titles[src], edited)

            out.append(dict(
                id=r.id, type=kind, question=r.question, answer=r.answer,
                gold_titles=gold_titles,
                gold_paragraphs={titles[j]: paras[j] for j in gold_idx},
                c2_removed_title=titles[remove], c2_replacement_title=rep[1],
                c2_replacement_text=rep[2], c2_auto_leak_titles=c2_leak,
                c2_context=c2,
                c3_edit=e, c3_slot=dslot, c3_edited_text=edited, c3_context=c3,
            ))
            got += 1
            print(f"built {kind} {r.id}: {r.question[:70]}")
    import os
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"), indent=1)
    print("wrote", OUT, len(out))


if __name__ == "__main__":
    main()
