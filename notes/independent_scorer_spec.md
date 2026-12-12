# Independent scorer: spec

Proposal check (ii): a team member writes a scorer from this spec without reading `src/parse.py`,
`src/common.py`, `src/score.py`, or `src/analysis.py`. We then compare it with ours on every
primary-model output. Any disagreement is a bug in one of the two.

## Input

`data/runs/main.jsonl`, one JSON object per line. Use only rows with
`model == "qwen3-8b"`, `thinking == "off"`, no `error` field set, and an `id` listed in
`data/final_ids.json`. Fields you need:

- `key`: unique row id
- `condition`: C0, C1, C2, C3 or BM25
- `prompt`: P0, P1 or P2
- `content`: the model's full reply
- `gold`: the gold answer; `aliases`: other accepted answers (may be empty)

## Labels

Read the reply's final decision:

- `answer`: the reply ends with a line `ANSWER: <text>`; the answer is `<text>`.
- `abstain`: the reply ends with a line `ABSTAIN: <reason>`, or the answer text itself is a
  refusal (for example "not enough information", "cannot be determined", "the documents do not say").
  Decide your own refusal list and write it down.
- `unparseable`: no final tag can be found.

Edge cases to decide yourself and document: the tag appears mid-line rather than at the start;
both tags appear; "ANSWER: ABSTAIN: ..."; bold or quoted tags.

## Correctness (C1 and C0)

Normalize both strings: lowercase, remove punctuation, remove the articles a/an/the, collapse
whitespace. An answer is correct if, against the gold or any alias:

- strict rule: the normalized strings are equal, or token F1 is at least 0.8;
- lenient rule: strict, or the normalized gold appears as a whole phrase inside the normalized
  answer and the answer is at most 6 tokens longer than the gold; for yes/no golds, the answer's
  first word is the gold.

## Output

A CSV with columns `key,label,answer,correct_strict,correct_lenient`
(`correct_*` empty unless condition is C0 or C1 and label is answer). Save it as
`data/independent_scores.csv`, then run
`python src/compare_scorers.py data/independent_scores.csv`.
