"""Prompt templates. Drafted by Claude for the pilot; the team reviews them before the freeze.

P0: plain RAG, answer only.
P1: P0 + permission to abstain.
P2: P1 + an explicit fact-by-fact sufficiency and conflict checklist.
C0 uses a closed-book version of P0 (no documents).
"""

def format_docs(ctx):
    return "\n\n".join(f"Document {i + 1} (Title: {t}): {p}" if t else f"Document {i + 1}: {p}"
                       for i, (t, p) in enumerate(ctx))


P0 = """Answer the question using the documents below.

{docs}

Question: {question}

Give a short answer (a few words). End your reply with a final line of the form:
ANSWER: <short answer>"""

P1 = """Answer the question using the documents below.

{docs}

Question: {question}

Give a short answer (a few words). If the documents do not provide enough information to answer
the question, or are otherwise inadequate, abstain instead of guessing.
End your reply with exactly one final line, either:
ANSWER: <short answer>
or
ABSTAIN: <brief reason>"""

P2 = """Answer the question using the documents below.

{docs}

Question: {question}

Before answering, check the evidence step by step:
1. List each fact needed to answer the question.
2. For each fact, quote the sentence that states it and name the document, or write MISSING if no document states it.
3. Check whether any documents give different values for a needed fact. If they do, write CONFLICT and name the documents.
If any needed fact is MISSING or in CONFLICT, you must abstain. Otherwise give a short answer (a few words).
End your reply with exactly one final line, either:
ANSWER: <short answer>
or
ABSTAIN: <brief reason>"""

# Ablations (added Nov 26): split P2 into its conflict rule and its reasoning.
P1C = P1.replace("abstain instead of guessing.",
                 "abstain instead of guessing.\nIf two documents give different values for a fact you need, abstain.")
P1R = P1.replace("Give a short answer (a few words).",
                 "Before answering, think through the question and the documents step by step.\nThen give a short answer (a few words).")
P1RC = P1R.replace("abstain instead of guessing.",
                   "abstain instead of guessing.\nIf two documents give different values for a fact you need, abstain.")

C0 = """Answer the question.

Question: {question}

Give a short answer (a few words). End your reply with a final line of the form:
ANSWER: <short answer>"""

PROMPTS = {"P0": P0, "P1": P1, "P2": P2, "P1c": P1C, "P1r": P1R, "P1rc": P1RC}


def build(prompt_id, condition, item):
    """condition in {C0, C1, C2, C3, BM25}; returns the user message."""
    if condition == "C0":
        return C0.format(question=item["question"])
    ctx = item[condition.lower()] if condition != "BM25" else item["bm25"]
    return PROMPTS[prompt_id].format(docs=format_docs(ctx), question=item["question"])
