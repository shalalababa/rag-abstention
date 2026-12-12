# Pilot report (Nov 25)

30 questions (20 bridge, 10 comparison), every C2/C3 edit passing the automatic checks and
Claude's first-pass read (`data/review_pilot_claude.jsonl`). Runs: `data/runs/pilot.jsonl`
(greedy, 6 model configs) and `data/runs/pilot_rec.jsonl` (Qwen3 recommended sampling,
qwen3-8b and qwen3.8-27b, thinking off and on). Scored with `src/score.py`. With n = 30 every
number below has a wide interval; the pilot is for setting up the main study, not for claims.

## What we fixed because of the pilot

1. **Decoding.** Greedy decoding made Qwen3 loop until the token cap in 20-37% of some cells
   (e.g. qwen3-8b with thinking on repeating "the birth date is not provided"). The Qwen3 model
   card warns against greedy decoding. Main runs use the card's sampling settings (thinking on:
   T=0.6, top-p 0.95, top-k 20; off: T=0.7, top-p 0.8, top-k 20), seed 0, one sample per cell;
   the primary config gets two extra seeds to measure sampling noise. This removed the 8B
   truncations entirely.
2. **qwen3.8-27b with thinking off still truncates on C2/C3 under P0 (30% / 17%).** These are not
   loops: the model writes its search into the reply ("Let's try Hyperreal by Muse. No. ... by
   Linkin Park. No.") and never commits or abstains. As pre-registered, a reply with no final
   tag counts as over-answering on C2/C3 and wrong on C1; we report the truncation rate
   separately. Cap raised to 2048 tokens (thinking off) so a long P2 checklist is never cut.
3. **Parser.** Accepts a tag in the middle of the last line; bare "unknown"/"unclear" count as a
   refusal only when they are the whole answer. On the pilot no C1 abstention contained the gold
   answer (no false refusals from the phrase list). Unparseable without truncation: 4 of ~2,300.
4. **Correctness.** Lenient rule (gold as a phrase in a short answer, or leading yes/no) added;
   strict rule (EM or F1 >= 0.8) is still reported. They differ by 0-10 points per cell.

## Results (recommended decoding; over = share answering, in points; P2-P1 is the H1/H3 effect)

| Model | C2 over P1 | C2 over P2 | C2: P1-P2 | C3 over P1 | C3 over P2 | C3: P1-P2 | C1 acc P0 / P1 / P2 |
|---|---|---|---|---|---|---|---|
| qwen3-8b, off | 40 | 17 | +23 [3, 43] | 90 | 33 | +57 [40, 73] | 90 / 73 / 80 |
| qwen3-8b, on | 7 | 13 | -7 | 47 | 3 | +43 [23, 63] | 93 / 93 / 93 |
| qwen3.8-27b, off | 17 | 7 | +10 [-3, 23] | 60 | 3 | +57 [40, 73] | 100 / 97 / 97 |
| qwen3.8-27b, on | 10 | 3 | +7 | 33 | 0 | +33 [17, 50] | 97 / 100 / 100 |

Greedy runs of qwen3-0.6b and qwen3-1.7b: 0.6B almost never abstains under any prompt (C2 over
97-100%); 1.7B abstains under P1 but P2 does not help it (C2 P1-P2 = -10, C3 = -7).

## What the pilot suggests

- **Missing vs conflicting evidence behave differently.** Once a model is strong (27B) or reasons
  (thinking on), permission to abstain (P1) already catches most missing-fact cases; P2 has little
  left to fix (ceiling). Conflicting evidence is different: even 27B with thinking answers 33% of
  C3 items under P1, and P2 brings every 8B+ config to 0-33% (mostly 0-3%).
- **Reasoning substitutes for the checklist on C2 but not on C3.** qwen3-8b thinking on: C2 P1 over
  = 7%, C3 P1 over = 47%.
- **The checklist needs scale.** No benefit at 0.6B/1.7B.
- **C1 cost.** For qwen3-8b without thinking, P1 alone costs 17 points of C1 accuracy and P2 costs
  10: plain permission over-refuses more than the checklist. With thinking or at 27B, costs are 0-3.
- **Memory.** Closed-book accuracy is 30-37%. On C2 under P0, 40-57% of answers are still correct
  (recalled). On C3 under P0, models pick the original value 60-70% and the edited value 23-27%.
  This motivates the fictionalized-entity variant (H9).
- **Sizing.** For H2 (qwen3-8b off), P0 and P2 disagree on C1 for d = 0.17 of questions; at n = 300
  the 90% CI half-width is about 1.645 * sqrt(0.17/300) = 3.9 points. No need to enlarge C1.
  The pilot estimate (-10) suggests H2 may be refuted for this config; we keep the margin as stated.

## Changes to hypotheses (set now, before the main runs)

- H1 and H3 keep their form and thresholds; primary config is qwen3-8b, thinking off,
  recommended decoding. H1 at 27B or with thinking on is expected to hit the ceiling; that is
  what H5/H6 now test, not a failure of H1.
- H5 (scale), restated: the C3 checklist effect (P1-P2 over-answer) is at most 5 points at 0.6B
  and 1.7B and at least 20 points at 8B, 14B and 27B. Refute: a 0.6B/1.7B effect with CI lower
  bound above 10, or an 8B+ effect with CI upper bound below 20.
- H6 (reasoning), restated: thinking on removes most of the C2 checklist effect but not the C3
  one. Support: with thinking on, the C2 effect's 95% CI upper bound is below 10 while the C3
  effect's lower bound is above 10 (for 8B and 27B). Refute: the C3 effect's upper bound is
  below 10 with thinking on.
- New secondary contrast on C1: acc(P2) - acc(P1) (does the checklist over-refuse less than
  plain permission?), reported for every config.
- These forms were chosen after seeing the pilot; the report will say so.

## Items for the team

- Read the three prompts in `src/prompts.py` before the main runs.
- Review page for the pilot set: `review/review_pilot.html` (30 items) - optional, a good warm-up
  before the main set.
