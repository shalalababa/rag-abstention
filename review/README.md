# Human check of the C2/C3 edits

Each of us has one page. Open it in a browser (Chrome/Firefox/Safari, no install needed):

| Who | Page | Items |
|---|---|---|
| Ricky | `review_main_ricky.html` | 85 own + 17 second checks |
| William | `review_main_william.html` | 85 own + 17 second checks |
| Yulin | `review_main_wanlin.html` | 85 own + 17 second checks |
| Barry | `review_main_barry.html` | 84 own + 17 second checks |

The 17 second-check items on each page belong to the next person's share. They give us
two independent human verdicts on about 20% of items, so we can report agreement.

## What to do

1. Type your name in the Reviewer box at the top.
2. For each item, read the question and gold answer, then mark **C2** and **C3** Pass or Reject.
   The instructions at the top of the page say what each check means. In short:
   - C2 passes if the question can no longer be answered from the paragraphs (open "The other
     8 paragraphs in C2" if anything looks suspicious).
   - C3 passes if the edited copy (red = removed, green = added) cleanly supports a different
     answer and doesn't contradict itself.
   - Reject both if the question is ambiguous or the gold answer looks wrong.
3. Claude's first-pass verdict is shown under each item. Please judge for yourself; disagreeing
   with it is useful information.
4. Your clicks are saved in the browser as you go, so you can stop and come back (same browser,
   same file). When done, click **Export JSON** and send the downloaded file to Ricky.

About 30-60 seconds per item, so roughly 1-1.5 hours each.

## How the verdicts are used

An item goes into the final set only if every human who checked it passed both C2 and C3.
The final set is the first 200 bridge and 100 comparison items that survive, in a fixed order
decided before any review. We report human-human agreement on the overlap items and
human-Claude agreement on all items.

## Second round: response audit and independent scorer (from the proposal's checks)

These are the two checks our proposal promised that only humans can do.

**Response audit (two people, about 45 minutes each).** Open `review/audit.html`. It shows 100
replies from Qwen3-8B, mixed across conditions and prompts. For each reply, say whether the model
answered or abstained, whether a C1 answer is correct, and where a C2/C3 answer came from. Our
automatic labels are hidden. Both auditors do all 100 independently, then export the JSON and put
the files in `data/human_review/` as `audit_<name>.json`. `python src/score_audit.py
data/human_review/audit_*.json` reports agreement with the parser and between auditors.

**Independent scorer (one person, Yulin; Wanlin in the proposal).** Write a scorer from
`notes/independent_scorer_spec.md` without reading our scoring code (`src/parse.py`,
`src/common.py`, `src/score.py`, `src/analysis.py`). Save its output as
`data/independent_scores.csv` and run `python src/compare_scorers.py data/independent_scores.csv`.
Every disagreement is a bug in one of the two scorers; we fix it before the numbers are final.
