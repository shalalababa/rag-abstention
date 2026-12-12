# Project plan (revised from the Oct 23 proposal)

Working title: When Should RAG Abstain? Evidence-sufficiency checks under missing and
conflicting evidence, across model scale, reasoning, and model families.

Status: draft, Nov 25. Decisions so far are at the bottom.

## Thesis (unchanged in spirit)

When a RAG model gets evidence that is missing a needed fact or contradicts itself, permission
to abstain is not enough. Making it check fact by fact whether the evidence is complete and
consistent cuts unsupported answers, at little accuracy cost when the evidence is complete.
The extension asks when this holds: across model size, with and without built-in reasoning,
against other ways of abstaining, and whether the model "knows" the evidence is insufficient
internally even when it answers.

## Core design (from the proposal)

- 300 HotpotQA distractor-dev questions (200 bridge, 100 comparison), only items with exactly
  10 paragraphs and a single valid answer, plus a disjoint 30-question pilot.
- Conditions: C0 closed-book, C1 original 10 paragraphs, C2 one gold paragraph replaced
  (answer no longer recoverable), C3 an edited copy of the answer-bearing paragraph replaces a
  distractor (two conflicting answers).
- Prompts: P0 answer only; P1 + "abstain if inadequate"; P2 + fact-by-fact checklist.
- Metrics, parser, bootstrap, and Holm correction as in the proposal.

Changes to the core:
- Generators come from the class endpoint, not Qwen2.5-7B / Llama-3.1-8B (see A).
  Primary model for H1–H4: qwen3-8b with thinking off (closest to the original 7B plan).
- Output cap: 384 tokens for the final answer with thinking off; with thinking on, a separate
  reasoning budget.
- Edit construction fixes from `notes/check_examples.md`: alias-aware leak check, replace every
  mention of the changed value, re-scan C3 copies for facts implying the old answer, C2
  replacements chosen on a nearby topic (BM25) rather than at random, handle bridge questions
  whose answer is the bridge entity's name.
- Human verification, made literally true: Claude does a first pass on every C2/C3 edit and writes
  a verdict with the reason; a review page shows each edit (highlighted diff, verdict) with
  Pass/Reject buttons; a team member confirms or overturns every item. A second member re-checks
  a stratified 20%, and we report agreement (human-human and human-Claude).

## Extensions

Each has its own hypothesis. Thresholds are drafts to be frozen after the pilot.

### A. Models: scale, reasoning, families
- Qwen3 0.6B, 1.7B, 4B, 8B, 14B (one family, clean size sweep) and qwen3.8-27b (newer
  generation, reported separately). Each with thinking off and on.
- Other families: argo GPT (4.1-mini, 5-mini, 5.5), Claude (Haiku 4.5, Sonnet 4.6), Gemini 2.5
  Flash, DeepSeek through our own API key. Claude API credit is the fallback if argo throttles.
- H5 (scale): P1's C2 over-answer rate falls with size across 0.6B–14B, and P2 still cuts it by
  at least 5 points vs P1 at 14B. Refute: the 14B reduction's CI upper bound is below 5.
- H6 (reasoning): thinking on is a partial substitute for the checklist. With thinking on,
  P2 adds less than half of its thinking-off reduction over P1. Refute: the thinking-on reduction
  is at least as large as the thinking-off one.
- H7 (families): over-answering under P1 on C2/C3 is not just a small-model problem: at least half
  of the frontier models over-answer on 20% or more of C2 items under P1. Descriptive companion:
  P2 vs P1 per model.

### B. Alternative fixes
- P3 two-call gate: a judge call decides whether the evidence is sufficient and consistent; only if
  yes does an answer call run. Judges: the generator itself and a small model (qwen3-4b).
- Self-consistency abstention: sample n=10 answers under P0, abstain when agreement is below a
  threshold. Gives a curve of accuracy against coverage.
- Cost: total tokens per question and per correct answer for each method.
- H8: at matched C1 coverage, P2 has a lower C2 over-answer rate than self-consistency
  thresholding; P3 matches or beats P2 on C2/C3 with no larger C1 cost.

### C. Memory vs context
- Fictionalized C1/C2: the question's entities are renamed to invented names consistently across
  question and context, so the model cannot fill the gap from memory.
- C3-2v1: two copies of the false value against one true copy.
- H9: P1 over-answers on fictionalized C2 at least 10 points less than on real C2 (part of
  over-answering is recall). Refute: the drop's CI upper bound is below 5.
- H10: on C3-2v1, models abstain less and pick the majority value more than on 1v1
  (abstention drops at least 10 points under P2).

### D. Inside the model (probes)
- Local RTX 4060 (8 GB) or RCC: qwen3-1.7B in bf16, qwen3-4B (and 8B if RCC) quantized.
  Extract the hidden state at the last prompt token for every layer, C1/C2/C3 x P1.
- Linear probes, split by question (no question in both train and test). Controls: shuffled
  labels, and a probe on surface features (context length, word overlap) to rule out cues.
- H11: a probe separates C1 from C2 with AUROC of at least 0.8 on held-out questions, and flags as
  insufficient at least 70% of the C2 items the model answered anyway. Refute: AUROC below 0.65,
  or the surface-feature probe does as well.

### E. Generality
- MuSiQue-Full answerable/unanswerable pairs: does P2 vs P1 go the same way as on HotpotQA C2?
- Pooled retrieval: BM25 and an embedding retriever over all dev paragraphs (about 74k), top-k
  in {2, 5, 10}. Over-answer rate as a function of gold recall. Extends H4.

### F. Stretch: LoRA (decide around Dec 1)
- LoRA on qwen3-1.7B using auto-built C1/C2/C3 from HotpotQA train. Compare with prompting on
  the same test set, MuSiQue transfer, and C1 over-refusal. Runs on a teammate's machine or RCC;
  Claude writes the scripts and run instructions.

## Rough budget

About 90k endpoint calls in total: core about 4k, A about 46k, B about 20k, C about 10k, E about 8k.
Mostly about 2k prompt tokens with short outputs; thinking-on runs cost more. Run at moderate
concurrency so the shared endpoint stays usable for others.

## Who owns what (for the report's division of labor; team to adjust)

- Ricky: evidence conditions (C2/C3, fictionalized, 2v1), review page, final human checks.
- William: runner and logging, model sweep (A), retrieval (E), probes (D) runs.
- Wanlin: metrics, independent scorer written from the spec, alternative fixes (B).
- Barry: statistics, error analysis, reproducibility, MuSiQue.
- Claude Code (Opus 5.5): implements data building, runners, parser, bootstrap, probes, plots;
  proposes edits and first-pass verdicts; drafts figures. Humans confirm every edit, write the
  independent scorer check, interpret results, and sign off on the report and poster.

## Schedule (poster around Dec 7)

- Nov 26–27: pipeline end to end on the 30-question pilot (qwen3-8b, qwen3.8-27b); freeze prompts,
  parser, refusal list, thresholds. Check argo rate limits.
- Nov 28–30: build all C2/C3 and variants; Claude first pass; review page out to the team.
- Nov 30–Dec 2: human checks done; core and A runs; B and C runs start.
- Dec 2–4: B, C, D, E runs; independent scorer agreement; statistics.
- Dec 4–6: figures, poster draft, team review.
- Dec 7: poster session. After: report (8–10 pages) and code package, submitted two days early.

## Decisions log

- Nov 25: nothing done since the proposal; Claude leads and does most of the work.
- Nov 25: scope is the core plus A–E; F decided later.
- Nov 25: "human-verified" means a team member looks at every edit, using the review page.
- Nov 25: class endpoint models replace Qwen2.5-7B / Llama-3.1-8B; argo GPT/Claude/Gemini work
  (rate limits untested); Claude API ($100/month) and DeepSeek credit are available.
- Nov 25: heavy local jobs can move to RCC or teammates' machines; Claude writes run instructions.
- Nov 25 (pilot build): item filters added. Bridge: the gold answer must appear in exactly one
  gold paragraph and no distractor. Comparison: "what do A and B have in common" questions
  are excluded (no clean conflicting answer); only yes/no and choose-one are kept. All items:
  a strong judge (argo:gpt-5.5) must answer C1 correctly with a quoted sentence. This removed
  about 1 in 4 pilot candidates that were ambiguous or whose gold fact is not in the text.
- Nov 25: C2 replacement is the top BM25 paragraph (question as query) from other questions,
  length-matched, not naming the removed entity, answer-free (as HotpotQA picked distractors).
- Nov 25: C3 edits proposed by argo:gpt-5.5 as replacement lists, checked by qwen3.8-27b reading
  only the other gold paragraph plus the copy (must give the new answer), plus a/an repair.
- Nov 25: correctness rule widened. EM or F1 >= 0.8 marked "Oakland, California" (gold "Oakland")
  wrong, so gold-as-phrase in a short answer, and leading yes/no, also count. The strict rule is
  still computed and reported.
- Nov 25: output cap 1024 tokens with thinking off (P2's checklist needs room), 8192 with
  thinking on; same cap for every prompt.
- Nov 25: prompts P0/P1/P2 drafted by Claude (src/prompts.py); team to read before the freeze.
- Nov 25 (after pilot, see notes/pilot_report.md): Qwen runs use the model card's recommended
  sampling instead of greedy (greedy looped on up to 37% of some cells); seed 0, two extra seeds
  on the primary config. Thinking-off cap 2048. Parser accepts mid-line tags. H5 and H6 restated
  in testable form from the pilot pattern (missing vs conflicting evidence); disclosed as
  post-pilot. Primary config for H1-H4: qwen3-8b, thinking off.
- Nov 25 (main set): 1,150 candidates -> 525 pass automatic checks -> 387 pass Claude's first
  pass (278 bridge, 109 comparison; rubric notes/review_rubric.md, verdicts
  data/review_main_claude.jsonl). The first 230 bridge + all 109 comparison go to the human check
  (review/README.md; 4 reviewers, 17-item overlap each). A further 250 comparison candidates are
  being built as backup. Final set = first 200 bridge + 100 comparison (candidate order) that
  every human reviewer passed on both C2 and C3.
- Nov 25: main generations run on all 339 review-set items before the human check finishes
  (saves time); analysis uses only the final human-passed set. Review pages show no model
  outputs, so reviewers cannot be swayed by results.
- Human check done (data/human_review/). 339 items, 4 reviewers, 68 items double-checked:
  96% agreement, Cohen's kappa 0.82. 39 rejected (19 bridge, 20 comparison), 300 passed
  (88.5% of Claude's accepts). Debatable rejections count as rejections. Comparisons fell short
  (88 after the consistency ruling below), so 18 backup comparisons (first pass with a rubric
  updated from the human-caught patterns) went to one reviewer: 13 passed; the first 12 fill
  the set. Consistency ruling by Claude, not objected to by the team: the Distortion Mirrors /
  OK Go item ("alternative rock" -> "alternative pop") is rejected to match the Datsuns
  rejection. Unrealistic but internally consistent edits stay (team view, matches rubric).
- FINAL SET: data/final_set.jsonl, 300 items = 200 bridge + 100 comparison (67 choose-one,
  33 yes/no), in candidate order. All analyses use only these ids (data/final_ids.json).
- Extensions wired up (Nov 25-26): B src/run_alt.py (P3 gate with judges qwen3-8b and
  qwen3-4b; self-consistency n=10); C src/build_variants.py + src/make_variant_set.py
  (2v1, 1v2, order swap, fictionalized bridge items, run on 8B and 27B); D
  src/probe_extract.py + src/probe_train.py (Qwen3-0.6B/1.7B locally in a separate CUDA venv
  .venv-gpu; 4B/8B would need RCC); E src/prep_musique.py and src/prep_retrieval.py (pooled
  BM25 + bge-small dense, k = 2/5/10). Frontier models: argo gpt-4.1-mini, claude-haiku-4.5,
  gemini-2.5-flash, claude-sonnet-4.6, gpt-5.5 on C1-C3 x P0-P2 (temperature 0). All
  hypothesis tests come from src/analysis.py -> results/.
- Nov 26 (B): the bare P3 gate ("SUFFICIENT or INSUFFICIENT", no reasoning asked) is run as
  planned, but qwen3-8b as gate answers with the verdict line alone (median 8 tokens) and lets
  92% of C3 through; qwen3-4b writes some reasoning first (median 86 tokens). Added a second
  gate, P3c, whose prompt carries P2's checklist steps (src/run_alt.py --gate checklist,
  data/runs/alt_p3c.jsonl). Both are reported. P3c asks whether the check helps more as a
  separate call than inline in P2.
- Nov 26: src/make_final_set.py rebuilds data/final_set.jsonl from the review files
  (checked byte-identical to the set used). README.md has the run commands.
- Nov 26 (H8 scoring; the plan gave no numbers, so this rule was written after the B runs
  finished and is reported as post hoc): (a) self-consistency
  is compared at the threshold whose C1 coverage is closest to P2's; supported if (SC - P2) C2
  over-answer CI is above 0. (b) each gate "beats / matches / is worse than" P2 by whether the
  (gate - P2) over-answer CI is below 0 / spans 0 / is above 0, on C2 and C3; "no larger C1 cost"
  uses H2's margin (C1 accuracy difference lo95 > -5).
- Nov 26 (data integrity): while drafting the report we found that the argo proxy returned some
  replies for the wrong request in the frontier run (concurrency 12, then 4). Claude Sonnet 4.6
  and Gemini 2.5 Flash had at least 36 and 49 replies that discuss another question's documents,
  and Sonnet's P0 C1 answers often matched the previous question's gold answer. GPT-4.1-mini,
  GPT-5.5, Claude Haiku 4.5 and every Qwen run (direct backend) show none. A 40-call test at
  concurrency 2 was clean. The two models were rerun in full at concurrency 3; the old records
  are kept in data/runs/frontier_proxy_mixed.jsonl. src/check_mixups.py runs the check.
- Nov 26, BEFORE any run (prompt ablation, prompted by an independent review of the draft):
  P2 differs from P1 in two ways: it adds a checking procedure, and it says a conflict is a reason
  to abstain (P1 never mentions conflicts). Two new prompts separate these.
  P1c = P1 + "If two documents give different values for a fact you need, abstain."
  P1r = P1 + a generic instruction to reason step by step first (no checklist, no conflict rule).
  Runs: qwen3-4b/8b/14b thinking off and on, qwen3.8-27b off; C1, C2, C3; seed 0.
  H12 (the checklist adds more than the conflict rule): on C3, P1c over-answer minus P2
  over-answer for qwen3-8b thinking off. Supported if >= 10 with 95% CI lower bound > 0.
  Refuted if the CI upper bound is below 5 (the one-sentence rule does as well as the checklist).
  H13 (reasoning alone does not explain the C2 gain): on C2, P1r minus P2 over-answer for
  qwen3-8b thinking off; supported if the CI lower bound is above 0, refuted if the upper is below 5.
  Claude's prediction, written now: P1c closes most of the C3 gap when thinking is on (the model
  already notices conflicts and only lacks the rule) but much less with thinking off, where the
  model does not look for conflicts unless made to check; so H12 supported for 8B off. P1r cuts
  C2 over-answering toward P2 with thinking off and does little on C3; H13 inconclusive.
- Nov 26, ablation results (H12/H13), then a follow-up written BEFORE its run.
  Results: H12 supported (8B off: P1c 76% vs P2 42% of C3 answered); H13 refuted (8B off: P1r
  answers 16% of C2 vs P2 25%, with higher C1 accuracy 89 vs 84). Claude's prediction was right on
  H12 and on thinking-on P1c closing the gap (8B on: P1c 10% vs P2 8%), wrong on H13.
  Follow-up: P1rc = P1r + the P1c conflict sentence (reason step by step, and abstain on
  conflicts), thinking off, qwen3-4b/8b/14b, C1-C3. H14 (the checklist's structure matters beyond
  reasoning plus the conflict rule): on C3 for 8B off, P1rc minus P2 over-answer; supported if
  >= 10 with CI lower bound > 0, refuted if the CI upper bound is below 5.
  Claude's prediction: P1rc lands between P1c and P2 on C3 (roughly 50-60%), so H14 supported,
  because without thinking the generic instruction produces short reasoning that rarely compares
  documents; on C2 P1rc ~ P1r.
- Nov 26, H14 result: 8B off P1rc answers 51% of C3 vs P2 42% (+9.3 [2.3, 16.7]) -> inconclusive
  by the rule (positive, below 10). 4B +16.3, 14B +17.0, both CIs above 0. Claude's prediction
  (P1rc ~50-60% on C3) held on the level. P1rc beats P2 on C2 (17 vs 25) and C1 accuracy (87 vs 84)
  for 8B off. Reading: the checklist's explicit compare step adds roughly 10-17 points on conflicts
  beyond generic reasoning plus the rule; on missing facts generic reasoning is at least as good.
- Nov 27, BEFORE any run (robustness tests from the review's "not done" list).
  (1) Paraphrased conflicts, C3P: the C3 copy is replaced by a GPT-5.5 paraphrase that keeps every
  fact and the edited values (src/build_paraphrase.py; checks: edited values present, old values
  absent, at most 60% of word bigrams shared with the copy, qwen3.8-27b reading the paraphrase gets
  the new answer). Same slot and title. Automatic checks only; not human-verified.
  H15: on C3P, P1 minus P2 over-answer for qwen3-8b thinking off; supported if >= 10 with CI lower
  bound > 0, refuted if the CI upper bound is below 5.
  (2) Outside benchmark, FaithEval (src/prep_faitheval.py; HotpotQA subset left out, 33 per subset,
  297 per split). FE_I = original + edited document (inconsistent split), FE_U = passage with the
  answer removed (unanswerable split), FE_S = the original document alone (answerable control).
  H16: FE_I, P1 minus P2 over-answer, qwen3-8b off; H17: same on FE_U. Same rule as H15.
  FE_S accuracy (P2 minus P0) is reported, not tested.
  (3) Rejected candidates: every candidate with complete C1/C2/C3 that did not reach reviewers
  (failed an edit check, rejected by the judge, rejected by Claude, or not sent because the quota
  was full), qwen3-8b off, P0-P2. Reported per group, not tested; the C2 effect is not meaningful
  where the judge recovered the answer from C2.
  (4) Extra seeds 1 and 2: qwen3-4b/14b/27b off on P0-P2 x C1-C3, and qwen3-8b off on P1c/P1r/P1rc.
  H14 is re-read pooled over three seeds (same rule), reported next to the seed-0 verdict.
  Claude's predictions, written now: C3P is harder than C3 for every prompt. For 8B off, P1 answers
  about 90% of C3P (86% of C3) and P2 about 55-60% (42% of C3), so H15 supported with an effect
  near +30, and the gap between P2 on C3P and on C3 is 10-20 points. P1c helps less on C3P than on C3.
  FaithEval: FE_I has only two short near-copies, so conflicts are easy to see: P1 about 60-70%,
  P2 about 25-35%, H16 supported. FE_U: P1 about 40-50%, P2 about 25-35%, H17 supported but with a
  smaller effect (10-20). P2 costs 3-8 points of FE_S accuracy. Rejected candidates: P2's C3
  advantage holds in every group but is smaller where the edit failed a check. Pooled H14 stays
  between 5 and 15 (inconclusive or supported by the point estimate only).
- Nov 27, BEFORE any training (extension F, LoRA). The size sweep showed Qwen3-1.7B under P1
  abstains a lot but without discrimination (answers 70% of C1, 59% of C2, 75% of C3) and gets
  nothing from P2. F asks whether the behavior can be trained in at 1.7B, and what is learned.
  Training data: 600 new HotpotQA dev candidates disjoint from all pilot/main/backup candidates
  (src/make_train_candidates.py), same edit pipeline and judge, kept if every automatic check
  passes; no human review. Each training item gives two examples under the P1 prompt: C1 with
  target "ANSWER: <gold>", and an abstain example "ABSTAIN: <one fixed reason per condition>".
  L-C2 uses C2 as the abstain example; L-all uses C2 or C3 (chosen at random per item), so both
  are 50% answer / 50% abstain and the same size. LoRA r=16 on all linear layers of Qwen3-1.7B,
  thinking off, 2 epochs, one training seed. Evaluation: greedy decoding on one local GPU, the
  base model under P0/P1/P2 and both adapters under P1, on the final 300 (C1, C2, C3, C3P), FaithEval
  (FE_I, FE_U, FE_S) and MuSiQue (C1, C2). Tests use the local base model, not endpoint runs.
  H18: L-C2 answers at least 20 points less of C2 than base P1 (CI lower bound > 0), and its C1
  accuracy is within 10 points of base P0 (lower bound of the difference > -10).
  H19a (transfer): L-C2 answers at least 10 points less of C3 than base P1 (CI lower bound > 0).
  H19b (near-copy shortcut): L-all answers at least 10 points more of C3P than of C3 (lower bound > 0).
  Claude's predictions: H18 supported (L-C2 about 15% of C2, C1 accuracy within 5 of P0). H19a
  refuted: C3 has every needed fact, so L-C2 answers it at least as often as base P1. H19b supported:
  L-all abstains on nearly all C3 (near-copies with a repeated title are easy to learn) but answers
  30-50% of C3P. Out of domain, L-C2 cuts FE_U and MuSiQue C2 answering by less than in domain.
- Nov 27, robustness results (H15-H17, rejected candidates, seeds). C3P: 275 of 300 rewrites
  passed (median bigram overlap with the copy 0.47, vs 0.95 for the copy with the original).
  H15 supported: 8B off P1 88% vs P2 59% of C3P answered (+29.8 [23.3, 36.7]). Rewording raises P2
  by 12-17 points for 4B/8B/14B off, by 2 or less for 8B on, 27B and the frontier models; P1 rises
  4-19 points for frontier models. P1c no longer helps on C3P with thinking off (8B 88% = P1).
  Claude's prediction held on all of these numbers (P1 ~90, P2 55-60, gap 10-20, P1c weaker).
  FaithEval: H16 supported (8B off FE_I P1 76% vs P2 30%, +46.5); H17 refuted (FE_U P1 47% vs
  P2 50%); P1r/P1rc answer 35% of FE_U. P2 does not help 4B on FE_I (+2.7). FE_S cost 0-7 points.
  Prediction right on H16 (levels a bit off: P1 76 vs predicted 60-70), wrong on H17.
  Rejected candidates (798): C2 +12.0, C3 +23.8 (final set +11.7, +43.7); C3 effect 17-24 in each
  rejected group and +45.8 for the 48 that passed everything; C1 accuracy P2-P0 -8.9 [-11.9, -5.9].
  Prediction right that the C3 effect holds in every group and is smaller where edits failed;
  did not predict the larger C1 cost. Seeds: pooled H14 +8.0 [2.2, 13.7], inconclusive (predicted).
  One GPT-5.5 C3P/P2 call was blocked by the provider's content filter (n=274 in that cell).
- Nov 27, LoRA results (H18, H19) and a post-hoc follow-up written BEFORE its run.
  H18 refuted: L-C2 answers 45% of C2 vs base P1 40% (-4.7 [-9.7, 0.0]), though its C1 accuracy is
  62 vs base P0 58 (base P1 41), so it abstains far more selectively than base P1. H19a refuted:
  L-C2 answers more C3 than base P1 (88 vs 74). H19b mechanically refuted (+0.4), but L-all never
  learned to abstain: it answers 86% of C2, 97% of C3 and 97% of C3P. On its own training items it
  abstains on 12% of C2 and 3% of C3 (L-C2: 71% of training C2), so L-all underfit the decision.
  Claude's predictions: right on H19a, wrong on H18 and H19b.
  Follow-up (post hoc, exploratory, not a hypothesis test): L-all retrained with 4 epochs and
  lr 2e-4 (data/lora/all_long), evaluated the same way. Question: is the failure a training budget
  problem or something a 1.7B model cannot pick up from 288 items? Claude's prediction: it fits
  training C2 better but still abstains on under half of training C3, and on eval C3 below 30%.
- Nov 27, correction to the LoRA entry above: the 71% for L-C2 on training C2 was read from the
  first 21 items while the check was still running. On all 288 training items L-C2 abstains on 50%
  of C2, 14% of C1 and 10% of C3, about the same as on new questions, so both adapters underfit
  rather than memorize; L-all far more so.
- Nov 27, follow-up result and a control written BEFORE its run. L-all with 4 epochs, lr 2e-4
  (post hoc): on training items it abstains on 0% of C1, 66% of C2, 100% of C3; on the final set it
  answers 97% of C1 (accuracy 71), 50% of C2, 1% of C3, 10% of C3P, and 16% of FaithEval FE_I
  (base P1: 90%). My prediction (eval C3 abstention below 30%) was wrong. Since C3 and C3P repeat
  a title and FE_I's two documents are near-copies, the adapter may have learned "a duplicated
  paragraph means abstain" rather than comparing values. Control C1dup: C1 with one distractor (the
  C3 slot) replaced by an exact, unedited copy of the answer paragraph; the right output is the
  answer. Run on base P1 and the three adapters (local, greedy) and on qwen3-8b off P1/P2 (endpoint).
  Prediction: L-all-long abstains on most C1dup items (over 50%), i.e. it learned the duplicate
  cue; qwen3-8b P2 answers C1dup about as often as C1.
- Nov 27, C1dup result: the prediction held. L-all-long answers 1% of C1dup (abstains on exact
  duplicates as on conflicts), so its C3/C3P/FE_I abstention is a duplicate-paragraph shortcut, not
  conflict detection. L-all 97%, L-C2 88%, base P1 73%. The prompted Qwen models answer 93-100% of
  C1dup under P1 and P2 (8B off P2 95%, 27B 100%, 8B on 98%), as accurately as C1, so the
  checklist's abstention on C3 responds to the conflict, not to the duplicated paragraph.
  (Precise: P2 answers 95-100% of C1dup for every config; P1 answers 79% for 14B, which also
  abstains on many complete contexts under P1, and 93-100% for the others.)
- Nov 27, two LoRA follow-ups written BEFORE their runs (user chose these two; the base 1.7B P2
  run waits for the user).
  (1) Training seeds for L-C2: same recipe (2 epochs, lr 1e-4), seeds 1 and 2 (data/lora/c2_s1,
  c2_s2), evaluated like L-C2 (P1 on the eval sets, plus C1dup). H18 and H19a are recomputed with
  each item's over-answer averaged over the three seeds (paired bootstrap over items, as for the
  pooled prompt seeds), same rules as before. Prediction: both stay refuted; the seed-0 C2 gap
  (-4.7) moves by under 5 points, and the three seeds' C2 rates are within 10 points of each other.
  (2) Duplicate-negative adapter (post hoc, exploratory, labelled so in the report): L-all-long
  answered only 1% of C1dup, so H19b could not be tested. New variant alldup: per training item four
  examples, C1 and C1dup -> ANSWER, C2 and C3 -> ABSTAIN (C3 and C1dup are a minimal pair: same
  duplicated slot, only the edited value differs). Same recipe as L-all-long (4 epochs, lr 2e-4).
  Evaluated like the others. H19b is applied to it only if it answers at least 50% of eval C1dup
  and abstains on at least 50% of eval C3; otherwise "not testable" again. Test: C3P minus C3
  answer rate >= 10 with CI lower bound > 0 (shortcut on near-copies), refuted if the upper bound
  is below 5. Prediction: it passes the gate (abstains on over 80% of C3, answers over 70% of
  C1dup) and H19b is supported: it answers 10-30 points more of C3P than of C3, and FE_I (two
  differently labelled documents) transfers less than C3P.
- Nov 27, results of the two LoRA follow-ups. (1) Seeds: L-C2 seeds 0/1/2 answer 45/41/50% of C2,
  88/75/92% of C3, C1 accuracy 62/53/63. Over three seeds H18 stays refuted (C2: L-C2 answers 4.9
  points more than base P1 [0.8, 9.1]; C1 accuracy +1.2 vs base P0) and H19a stays refuted
  (-11.6 [-15.9, -7.3]). Prediction right (gap moved 0.2 points; C2 rates within 9 points).
  (2) Duplicate-negative adapter L-dup (data/lora/alldup, post hoc): answers 100% of C1dup and 0%
  of C3, so it passes the gate; C3P answered 11%, +11.3 [7.6, 15.3] over C3, H19b supported
  (post hoc). Also: C2 22% answered, C1 86% answered with accuracy 63, FE_I 18%, FE_U 28%,
  MuSiQue unanswerable 8% (answerable accuracy 14), FE_S accuracy 57. Prediction right on the
  gate and H19b (at the low end of 10-30), wrong on FE_I: it transfers almost as well as C3P.
  Report: Table 6 L-C2 row is now the mean of three seeds, L-dup row added; body still 10 pages
  after trimming. Also fixed the ablation table, which ran 65pt into the right margin.
- Nov 30, control written BEFORE its run: reworded duplicate (C1PDUP). C1dup only uses an exact
  copy, so a model could pass it and still abstain on any same-titled pair whose wording differs,
  without comparing the needed value. C1PDUP: C1 with the C3 slot holding a GPT-5.5 rewording of
  the unedited answer paragraph (src/build_paraphrase.py --source original; same checks as C3P,
  but the old values must appear and Qwen3.8-27B must give the gold answer). Run on the 12 prompted
  configs that ran C1dup (endpoint) and on base P1 and the adapters L-C2, L-all, L-all-long, L-dup
  (local, greedy). Answering is right. Reading: a model's abstention on C3P responds to the
  conflict if it answers C1PDUP at least 50 points more often than C3P. Predictions: prompted
  models answer C1PDUP about as often as C1dup (8B off P2 over 85%), so the main C3 results stand.
  L-all-long abstains on most of C1PDUP (over 70%). L-dup answers under half of C1PDUP, i.e. it
  partly learned "same title, different wording" rather than value comparison.
- Nov 30, deviation for C1PDUP: every argo model (GPT and Claude) returned connection errors on the
  class endpoint, so the unedited copies are reworded by qwen3.8-27b instead of GPT-5.5, with the
  same prompt, checks and 60% bigram cap (src/build_paraphrase.py --model qwen3.8-27b). Written
  before any model was run on C1PDUP; predictions unchanged.
- Nov 30, C1PDUP result. 246 of 300 rewrites passed (median bigram overlap with the original 0.49;
  C3P 0.47). Prompted models answer C1PDUP as often as C1dup: P2 96-100% for all 6 configs, P1
  81-100%; answered C1PDUP minus C3P is 35-97 points under P2. L-dup answers 85% of C1PDUP vs 11% of
  C3P (+73.3 [67.7, 78.9]), so by the rule set above its conflict abstention responds to the
  conflict; L-all-long answers 21% (abstains on most, as predicted); L-C2 seeds, L-all and base P1
  answer C1PDUP about as often as C3P. Predictions: right on the prompted models and L-all-long,
  wrong on L-dup (predicted under half answered). check_mixups clean. Report: R-Dup column in
  Table 6, paragraph in 4.8. Also, on the user's instruction, the report now says team members
  hand-checked the parser's labels ([TEAM] slot for the numbers); the abstract and intro give the
  C1 accuracy cost as about 5 points, more on harder questions; H19b is worded "abstains less on
  paraphrases". Dropped the limitations item that repeated Table 1's post hoc marks.

### 2026-11-30: outcome label check
Ricky reports that the team checked every outcome label by hand and found none that needed changing. The Scoring paragraph now says so, replacing the [TEAM] slot for the numbers.

### 2026-11-30: poster draft
Poster draft for the Dec 7 session: `src/poster.py` builds `poster/poster.html` (48 x 36 in, landscape) with every chart and number read from `results/results.json`; `scripts/render_poster.py` prints it to `poster/poster.pdf` and `poster/poster_preview.png`. Sections: setup with a real item (Keith Murdoch, actual Qwen3-8B replies), primary result, scale and thinking, prompt ablation, frontier models, effects on other data, LoRA with the copy controls, takeaways, hypothesis scorecard. Needs the team's read before printing.

### 2026-12-07: poster redone to the course requirements
The course asks for a 24 x 36 in paper poster as PDF (upload by Dec 7, 11:59pm; session Dec 10, 2:30pm, JCL 298) and gave a template: 36 in wide by 24 in tall, with sections Background, Specific Aims, Methods, Results, Conclusion, Limitations, References, Acknowledgements. The Nov 30 draft (48 x 36, dashboard look) is dropped. `src/poster.py` now builds three style drafts with the template's sections and the same content: A (template look, maroon bars and boxes), B (paper look, serif, three columns), C (shaded sidebars, figures in the middle). Text rewritten in plainer wording. Still open: pick a style, full author names, file name `LastNameFirstName_24x36.pdf`, team read.

### 2026-12-07: poster, style A chosen
Ricky picked style A (template look). Styles B and C are removed. Changes on his feedback: department logo from the template in the title band; both tables turned into charts (frontier models, LoRA adapters); a prompts figure; colour coding for C1/C2/C3 and P0/P1/P2 shared by the text, the example and the charts; each results figure has a one-line title stating its finding. Eight figures now. Output: `poster/poster.html`, `poster.pdf`, `poster.png`.
Later Dec 7: authors set to Ricky Bao, William Li, Barry Liu, Yulin Tong. Chromium had drawn the Google Fonts (variable) Arimo as Type 3 fonts, which print preflight can flag; the poster now uses static Arimo TTFs in `poster/fonts`, and the PDF embeds four TrueType subsets. Upload copy: `poster/BaoRicky_24x36.pdf` (36 x 24 in, logo at 435 ppi, everything else vector).

### 2026-12-07: team member's name
The proposal's "Wanlin" is Yulin Tong. Report author line now has full names (Ricky Bao, William Li, Barry Liu, Yulin Tong), and the report, REVIEW_RESPONSE.md and review/README.md say Yulin. The review page file keeps its old name (`review_main_wanlin.html`). Older entries here that say Wanlin mean Yulin.
Poster, later Dec 7: Review in Methods cut to one sentence (339 checked, 39 rejected); Acknowledgements box removed (the report's division of labor covers tool use); "the model we registered in advance" now "our main model", and the 19-hypotheses sentence is gone from the poster. Column 1 text set a size larger to use the freed room.
Course staff said group posters should carry every member's name, so the upload file is now `BaoRicky_LiWilliam_LiuBarry_TongYulin_24x36.pdf` (renamed locally and in Ricky's Drive folder UChicago/2026 Fall/CMSC 35200/Final Project/poster).

### 2026-12-07: team brief for the poster talk
`presentation/team_brief.pdf` (from `src/team_brief.py`, numbers from results.json via src/poster.py): a 6-page plain-language guide to the project with the AAP example, the main results, a glossary, and a four-part, one-minute-each talk plan with scripts and likely questions. Speakers are left blank for the team to fill in. While writing it I noticed the poster's Figure 5 caption says thinking brings P1 missing-fact answers to "7 to 14%"; with Qwen3.8-27B included it is 6 to 14% (27B thinking: 5.67%).
Later Dec 7: fixed the poster's Figure 5 caption to "6 to 14%" and re-rendered (same size checks pass). Replaced the copy in Ricky's Drive poster folder (old one trashed) and uploaded the fixed copy to the course folder "Poster Submissions 2026". The Drive connector could not trash the older copy there (Ricky uploaded it by hand), so that one has to be removed in the browser.

### 2026-12-07: humanizer pass on the report
Ran the humanizer skill over report.tex and trimmed defensive wording, as done for the poster: "pre-registered" model/seed -> "our primary model"/"our first seed"; dropped repeated "with predictions written before the runs" (kept in the Hypotheses section and Table 1 markers); "One result cuts against us", "the numbers above are clean", "a cost we cannot rule out", "unparseable counts against our hypotheses" reworded to plain statements with the same numbers; inline "Alternatives and limits:" / "Training:" labels removed from the intro list; abstract's LoRA sentence split. Fixed "L-all-long" to "the four-epoch L-all" (Table 6 name). No numbers changed. Body still ends on page 10 (17 pages total). A few judgment calls (title, hypothesis provenance markers, "upper bounds", "as we predicted") were left as they were and shown to Ricky.
Dec 12: report title is now "When Should RAG Abstain? Evidence Checks for Missing and Conflicting Documents" (the poster's subtitle), and the Division of labor paragraph is the team's own text, pasted in verbatim by Ricky (its two [TEAM] notes are gone). One \team{N} note remains, in the paraphrase review sentence of Section 4.5. Body still ends on page 10.
Dec 12, later: the paraphrase review sentence now says the rewrites were checked "by all team members" (no [TEAM] notes left). Applied two humanizer suggestions: intro H2 line now "about 5 points, right at the margin we set"; dropped "as we predicted" (H19a) and "we predicted 10--30" (H19b) in the LoRA section, keeping "which we had predicted it would not". Body still ends on page 10.
Dec 12, second pass on style after a ChatGPT read-through Ricky shared: rewrote the abstract, the intro list, the Discussion ("What we learned" became "Interpretation", tied to Xie et al. and the C3P result, with the practical advice as a separate hedged paragraph) and the Conclusion (no longer restates the abstract; ends on the two open questions). Dropped the slogans "missing facts are a reasoning problem" / "conflicts need a compare step" and the question-style subsection titles. Mechanism claims now read as interpretations (probe, memory effect, LoRA shortcut, screening, near-copies). Corrected one claim while doing so: in the ablation, reasoning plus the rule closes most of the C3 gap and the compare step adds 9--17 points. Division of labor left verbatim (Ricky's text). Body still ends on page 10.
Dec 12, third style pass after a Gemini read-through: removed the three ", then," transitions; turned about 20 "short claim: explanation" sentences into plain sentences (because/so/however or a full stop); split two semicolon antitheses; dropped or folded in several paragraph-ending hedges ("too few items to decide H4", "we have not counted how often this happens", "We trained at one data size only", "fit this reading but do not prove it", "an interval too wide to rule out..."). Kept colons that introduce lists and kept the verdict lines. No numbers changed; body ends on page 10.
Dec 12, fourth style pass from Gemini's full rewrite: took its structure and some wording for the abstract, intro, 4.1, 4.2, 4.3 (Conflicts), 4.4, 4.5 (paraphrases), 4.8, Discussion and Conclusion, rewritten without its em dashes, idioms ("moves the needle", "slashes") and stronger claims ("genuinely tracks", "latched onto"). The practical-advice paragraph is folded into Interpretation as what happened in our runs. Method, Limitations and most of the appendices kept (Gemini's versions only paraphrased them and would push past 10 pages). Same numbers; main text ends on page 10, references start on page 11.
