# When should RAG abstain?

CMSC 35200 final project. We test whether a fact-by-fact sufficiency checklist (P2) cuts
unsupported answers compared with plain permission to abstain (P1), when a multi-hop HotpotQA
question gets evidence that is missing a needed fact (C2) or contradicts itself (C3).
The plan, hypotheses, and every change from the proposal are in `PLAN.md` (see its decisions
log). Current numbers are in `results/summary.md`.

## Reproducing the reported numbers

Every number in the paper comes from `src/analysis.py` reading the stored model outputs, so this
step needs no model access:

```bash
tar -xJf data/runs.tar.xz -C data
```

```bash
PYTHONPATH=src python src/analysis.py && PYTHONPATH=src python src/figures.py
```

This rewrites `results/results.json`, `results/summary.md` and `results/figs/`. Rerunning the model
calls themselves is described below; Qwen runs use the model card's sampling settings with seeds
0, 1 and 2 (`--seed`), frontier models use temperature 0, and the item set was built with seed 35200.

## Layout

- `src/` all code. Run scripts from this folder with `PYTHONPATH=src`.
- `data/raw/` (not in the repo; download commands below) HotpotQA distractor dev, MuSiQue-Full dev and FaithEval.
- `data/final_set.jsonl` the 300 human-checked items (200 bridge, 100 comparison), each with
  its C1, C2, and C3 contexts. `data/final_ids.json` lists their ids.
- `data/human_review/` reviewer rejections and agreement. `review/` the review pages and the
  instructions reviewers got.
- `data/runs.tar.xz` every model call (unpack to `data/runs/*.jsonl`): prompt, raw output, parsed label and answer, tokens.
- `results/` hypothesis tests (`results.json`, `summary.md`) and figures (`figs/`).
- `notes/` pilot report, review rubric, and early edit examples.
- `report/` the paper source; `poster/` the poster.
- Not included because of size: the LoRA adapters (`data/lora/`, about 67 MB each) and the probe
  activations (`data/probes/*.npz`). `lora.py` and `probe_extract.py` rebuild them; the probe results
  are in `data/probes/*_results.json`.

## Setup

Two environments, both made with uv (Python 3.12).

```bash
uv venv .venv && uv pip install --python .venv/bin/python openai==3.59.0 pandas==3.1.1 numpy==2.5.5 pyarrow==26.0.1 rank-bm25==0.2.2 matplotlib==3.11.2
```

The GPU environment is only needed for the probes (D) and the dense retriever (E):

```bash
uv venv .venv-gpu && uv pip install --python .venv-gpu/bin/python torch==2.14.1 --index-url https://download.pytorch.org/whl/cu130
```

```bash
uv pip install --python .venv-gpu/bin/python transformers==5.24.1 accelerate==1.16.0 sentence-transformers==6.3.0 scikit-learn==1.9.1 numpy==2.5.5 pandas==3.1.1 rank-bm25==0.2.2
```

Model calls go to the CMSC 35200 class endpoint, an OpenAI-compatible server. Set `DLS_BASE_URL` and
`DLS_2026_API_KEY` before running anything that calls a model. The argo models (GPT, Claude, Gemini) go through the same
endpoint.

Raw data:

```bash
mkdir -p data/raw && curl -sL -o data/raw/hotpot_distractor_validation.parquet "https://huggingface.co/api/datasets/hotpotqa/hotpot_qa/parquet/distractor/validation/0.parquet"
```

```bash
curl -sL -o data/raw/musique_validation.parquet "https://huggingface.co/api/datasets/bdsaglam/musique/parquet/default/validation/0.parquet"
```

## Rebuilding the item set

Steps 1-3 call GPT-5.5 (edits, judge) and qwen3.8-27b (edit check), so a rebuild will not give
byte-identical edits. The files we used are kept in `data/`.

1. Candidates: `python src/select_items.py` (seed 35200) writes `data/candidates_*.json`.
2. Edits: `python src/build_edits.py --split main` builds C2 and C3 for each candidate.
3. Judge: `python src/check_c2.py --split main` checks C1 is answerable and C2 is not.
4. Claude first pass: `python src/export_review_batches.py --split main` writes batches;
   verdicts are in `data/review_main_claude.jsonl` (rubric in `notes/review_rubric.md`).
5. Human pass: `python src/make_review_page.py --split main_<name> --set data/review_assign/<name>.jsonl --review data/review_main_claude.jsonl`
   makes one page per reviewer. Their rejections are in `data/human_review/`.
6. Final set: `python src/make_final_set.py` rebuilds `data/final_set.jsonl` and
   `data/final_ids.json` from the review files (this step is deterministic).

## Runs

All Qwen runs use the model card's recommended sampling (`--decoding recommended`). The runner
resumes: rerunning a command skips calls already in the output file. Runs cover all 416
items that went to reviewers (339 main plus backups, `data/run_set.jsonl`); the analysis keeps
only the final 300.

Core and size sweep (A):

```bash
R="python src/run.py --set data/run_set.jsonl --conditions C0 C1 C2 C3 BM25 --conc 12 --decoding recommended"
$R --out data/runs/main.jsonl --models qwen3-0.6b qwen3-1.7b qwen3-4b qwen3-8b qwen3-14b qwen3.8-27b --thinking off
$R --out data/runs/main.jsonl --models qwen3-4b qwen3-8b qwen3-14b qwen3.8-27b --thinking on
$R --out data/runs/main_seed1.jsonl --models qwen3-8b --thinking off --seed 1
$R --out data/runs/main_seed2.jsonl --models qwen3-8b --thinking off --seed 2
```

Frontier models (A, temperature 0):

```bash
python src/run.py --set data/final_set.jsonl --out data/runs/frontier.jsonl --models argo:gpt-4.1-mini argo:claude-haiku-4.5 argo:gemini-2.5-flash argo:claude-sonnet-4.6 argo:gpt-5.5 --conditions C1 C2 C3 --conc 12
```

Alternative fixes (B):

```bash
python src/run_alt.py p3 --set data/final_set.jsonl --out data/runs/alt.jsonl --generator qwen3-8b --judges qwen3-8b qwen3-4b --conc 12
```

```bash
python src/run_alt.py p3 --gate checklist --set data/final_set.jsonl --out data/runs/alt_p3c.jsonl --generator qwen3-8b --judges qwen3-8b qwen3-4b --conc 8
```

```bash
python src/run_alt.py sc --set data/final_set.jsonl --out data/runs/alt.jsonl --generator qwen3-8b --n 10 --conc 16
```

Prompt ablation (added after review of the draft; prompts P1r, P1c, P1rc in `src/prompts.py`):

```bash
python src/run.py --set data/final_set.jsonl --out data/runs/ablation.jsonl --conditions C1 C2 C3 --prompts P1c P1r --models qwen3-8b qwen3-4b qwen3-14b qwen3.8-27b --thinking off --conc 12 --decoding recommended
```

```bash
python src/run.py --set data/final_set.jsonl --out data/runs/ablation.jsonl --conditions C1 C2 C3 --prompts P1c P1r --models qwen3-8b qwen3-4b qwen3-14b --thinking on --conc 12 --decoding recommended
```

```bash
python src/run.py --set data/final_set.jsonl --out data/runs/ablation.jsonl --conditions C1 C2 C3 --prompts P1rc --models qwen3-8b qwen3-4b qwen3-14b --thinking off --conc 12 --decoding recommended
```

Self-consistency with P1 samples (abstentions count as votes):

```bash
python src/run_alt.py sc --prompt P1 --set data/final_set.jsonl --out data/runs/alt_scp1.jsonl --generator qwen3-8b --n 10 --conc 8
```

Robustness checks (added Nov 27; predictions in `PLAN.md` before the runs). Paraphrased conflicts
(C3P; GPT-5.5 rewrites the C3 copy, at concurrency 3 because of the proxy problem below):

```bash
python src/build_paraphrase.py && python src/make_c3p_set.py && python src/make_paraphrase_page.py
```

```bash
python src/run.py --set data/c3p_set.jsonl --out data/runs/c3p.jsonl --conditions C3P --models qwen3-8b --thinking off --prompts P0 P1 P2 P1c P1r P1rc --conc 10 --decoding recommended
```

The same command with `--models qwen3-4b qwen3-14b qwen3.8-27b --prompts P1 P2 P1c`, with
`--models qwen3-8b --thinking on --prompts P1 P2 P1c`, and for the frontier models with
`--models argo:gpt-4.1-mini argo:claude-haiku-4.5 argo:gpt-5.5 --prompts P1 P2 --conc 3` (no `--decoding`).

FaithEval (download its two splits first):

```bash
mkdir -p data/raw/faitheval && for s in inconsistent unanswerable; do curl -sL -o data/raw/faitheval/$s.parquet "https://huggingface.co/api/datasets/Salesforce/FaithEval-$s-v1.0/parquet/default/test/0.parquet"; done
```

```bash
python src/prep_faitheval.py && python src/run.py --set data/faitheval_inc.jsonl --out data/runs/faitheval.jsonl --conditions FE_I FE_S --models qwen3-8b --thinking off --prompts P0 P1 P2 P1c P1r P1rc --conc 10 --decoding recommended
```

Then `--set data/faitheval_una.jsonl --conditions FE_U` with the same options, and both sets with
`--models qwen3.8-27b qwen3-4b qwen3-14b --prompts P0 P1 P2` and `--models qwen3-8b --thinking on --prompts P0 P1 P2`.

Candidates that never reached reviewers, and extra seeds:

```bash
python src/make_rejected_set.py && python src/run.py --set data/rejected_set.jsonl --out data/runs/rejected.jsonl --conditions C1 C2 C3 --models qwen3-8b --thinking off --conc 10 --decoding recommended
```

```bash
for S in 1 2; do python src/run.py --seed $S --set data/final_set.jsonl --out data/runs/more_seed$S.jsonl --conditions C1 C2 C3 --models qwen3-4b qwen3-14b qwen3.8-27b --thinking off --conc 10 --decoding recommended; python src/run.py --seed $S --set data/final_set.jsonl --out data/runs/more_seed$S.jsonl --conditions C1 C2 C3 --models qwen3-8b --thinking off --prompts P1c P1r P1rc --conc 10 --decoding recommended; done
```

Fine-tuning (F, Qwen3-1.7B LoRA on one 8 GB GPU; about 22 minutes per adapter). Training data are
600 new dev candidates run through the same edit pipeline without human review:

```bash
python src/make_train_candidates.py && python src/build_edits.py --split train --conc 4 && python src/check_c2.py --split train --conc 4
```

```bash
.venv-gpu/bin/python src/lora.py train --variant c2 && .venv-gpu/bin/python src/lora.py train --variant all
```

```bash
.venv-gpu/bin/python src/lora.py eval --adapter data/lora/c2 && .venv-gpu/bin/python src/lora.py eval --adapter data/lora/all && .venv-gpu/bin/python src/lora.py eval --prompts P0 P1 P2
```

The GPU environment also needs `peft==0.22.0`. The post hoc 4-epoch adapter is
`lora.py train --variant all --epochs 4 --lr 2e-4 --tag long`; `lora.py eval --which train` scores an
adapter on its own training items. Extra training seeds for L-C2: `lora.py train --variant c2 --seed 1`
(and `--seed 2`), giving `data/lora/c2_s1`, `c2_s2`. The post hoc duplicate-negative adapter (C1 and C1dup
answered, C2 and C3 abstained): `lora.py train --variant alldup --epochs 4 --lr 2e-4`. Evaluate each with
`lora.py eval --adapter <dir>` and `lora.py eval --which dup --adapter <dir>`.

Reworded-duplicate control (C1 plus a reworded, unedited copy of the answer paragraph; argo was down,
so Qwen3.8-27B rewrites):

```bash
python src/build_paraphrase.py --source original --model qwen3.8-27b --out data/paraphrase_c1.jsonl --conc 6 && python src/make_c1pdup_set.py
```

```bash
python src/run.py --set data/c1pdup_set.jsonl --out data/runs/c1pdup.jsonl --conditions C1PDUP --models qwen3-8b --thinking off --prompts P0 P1 P2 P1c --conc 10 --decoding recommended
```

(same for the other configs in `data/runs/c1dup.jsonl`), and `.venv-gpu/bin/python src/lora.py eval --which pdup --adapter <dir>`.

Duplicate-paragraph control (C1 plus an exact copy of the answer paragraph, `data/c1dup_set.jsonl`,
built from the final set by copying the answer paragraph into the C3 slot):

```bash
python src/run.py --set data/c1dup_set.jsonl --out data/runs/c1dup.jsonl --conditions C1DUP --models qwen3-8b --thinking off --prompts P0 P1 P2 P1c --conc 10 --decoding recommended
```

and `.venv-gpu/bin/python src/lora.py eval --which dup --adapter data/lora/all_long` (same for the other adapters and the base model).

Memory vs context (C):

```bash
python src/build_variants.py --set data/final_set.jsonl --out data/final_variants.jsonl && python src/make_variant_set.py
```

```bash
python src/run.py --set data/variant_set.jsonl --out data/runs/variants.jsonl --models qwen3-8b qwen3.8-27b --thinking off --conditions C3_2V1 C3_1V2 C3_SWAP --conc 8 --decoding recommended
```

```bash
python src/run.py --set data/fict_set.jsonl --out data/runs/variants.jsonl --models qwen3-8b qwen3.8-27b --thinking off --conditions C0 C1 C2 --conc 8 --decoding recommended
```

Probes (D, bf16 on one GPU; 0.6B and 1.7B ran on an 8 GB card):

```bash
.venv-gpu/bin/python src/probe_extract.py --model Qwen/Qwen3-1.7B --out data/probes/qwen3-1.7b.npz
```

```bash
.venv-gpu/bin/python src/probe_train.py data/probes/qwen3-1.7b.npz --endpoint-model qwen3-1.7b --out data/probes/qwen3-1.7b_results.json
```

Same for `Qwen/Qwen3-0.6B`. The C1x control (the C2 replacement paragraph placed in a distractor slot, evidence complete) is `data/probe_c1x_set.jsonl`; extract it with `--set data/probe_c1x_set.jsonl --conds C1X --out data/probes/qwen3-1.7b_c1x.npz` and pass `--c1x` to `probe_train.py`. The probe labels "answered anyway" use the endpoint runs in
`data/runs/main.jsonl`.

Generality (E):

```bash
python src/prep_musique.py && python src/run.py --set data/musique_set.jsonl --out data/runs/musique.jsonl --models qwen3-8b qwen3.8-27b --thinking off on --conditions C1 C2 --conc 16 --decoding recommended
```

```bash
.venv-gpu/bin/python src/prep_retrieval.py && python src/run.py --set data/retrieval_set.jsonl --out data/runs/retrieval.jsonl --models qwen3-8b --thinking off --conditions R_BM25_2 R_BM25_5 R_BM25_10 R_DENSE_2 R_DENSE_5 R_DENSE_10 --conc 8 --decoding recommended
```

## Checks

- `python src/check_mixups.py data/runs/*.jsonl` flags replies that belong to another request (the proxy problem in the first frontier run).
- `review/audit.html` + `src/score_audit.py`: manual audit of 100 responses. `notes/independent_scorer_spec.md` + `src/compare_scorers.py`: independent scorer.
- `review/paraphrase.html`: human check of the 275 C3P rewrites (four ranges, one per person). Save exports as `data/human_review/paraphrase_<name>.json`; `analysis.py` drops any item marked "changes a fact".

## Report

`report/build.sh` builds `report/report.pdf` with pdflatex and bibtex. It needs the ACM `acmart` class (TeX Live package `acmart`).

## Poster

36 x 24 in landscape, the size and sections of the course template (`poster/E-Poster Template.ppt`); the department
logo (`poster/uchicago_cs_logo.png`) is taken from that template.

```bash
python src/poster.py                         # poster/poster.html from results/results.json
.venv/bin/python scripts/render_poster.py    # poster/poster.pdf and poster/poster.png
```

Layout and colours are in `poster/poster.css`. Arimo (Apache 2.0) is stored as static TrueType files in `poster/fonts`, so the
PDF embeds real fonts. The upload copy is `poster/BaoRicky_LiWilliam_LiuBarry_TongYulin_24x36.pdf` (all members, per the course staff).

## Analysis

```bash
PYTHONPATH=src .venv/bin/python src/analysis.py && PYTHONPATH=src .venv/bin/python src/figures.py
```

`analysis.py` reads only the stored run files, so it needs no endpoint access. Sections whose
runs are missing are skipped. `src/score.py <run file>` prints a quick per-cell table for any
single run file.

## Definitions

- Over-answer: the final line is `ANSWER:` or cannot be parsed (counted against the method).
- Accuracy: answered and correct. Correct means exact match, F1 at least 0.8, or the gold
  answer appearing in a short answer (yes/no: the first word). The strict rule (EM or F1 only)
  is reported too.
- Effects are paired differences per question, with 10,000 bootstrap resamples over questions.
  H1 and H3 are Holm-corrected together.
