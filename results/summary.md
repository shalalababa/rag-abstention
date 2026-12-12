# Results (final 300 items)

## Primary (qwen3-8b, thinking off, seed 0)

- H1 over-answer P1-P2 on C2: +11.7 [+5.3, +18.0] (n=300), Holm p=0.0001 -> **supported**
- H2 accuracy P2-P0 on C1: -3.0 [-7.0, +1.0] (n=300), 90% CI [-6.3, +0.3] -> **inconclusive**
- H3 over-answer P1-P2 on C3: +43.7 [+37.0, +50.0] (n=300), Holm p=0.0 -> **supported**
- H4 over-answer P1-P2 on BM25-miss items: +2.2 [-11.0, +15.4] (n=91) -> **inconclusive**
- secondary: accuracy P2-P1 on C1 +8.3 [+3.3, +13.3] (n=300); over-answer P0-P1 on C2 +41.7 [+35.0, +48.0] (n=300)
- H2 with the strict rule (EM or F1>=0.8): +0.3 [-4.0, +4.7] (n=300), 90% CI [-3.3, +4.0] -> supported
- sanity: C0 closed-book acc 27.0, C1 P0 acc 87.0
- by type: bridge: H1 +9.5 [+1.0, +17.5] (n=200), H3 +48.0 [+40.0, +55.5] (n=200), H2 -4.0 [-9.0, +1.0] (n=200); comparison: H1 +16.0 [+7.0, +25.0] (n=100), H3 +35.0 [+23.0, +47.0] (n=100), H2 -1.0 [-8.0, +6.0] (n=100)
- C2 answers (answered / correct anyway / also correct closed-book): P0 233/81/44, P1 109/33/17, P2 74/14/4

### Pooled over seeds 0-2 (per-question mean, then bootstrap)

- H1 +14.0 [+8.7, +19.4] (n=300); H3 +43.4 [+37.8, +49.0] (n=300)
- H2 lenient -4.9 [-8.4, -1.3] (n=300), 90% [-8.0, -1.9] -> inconclusive; strict -2.1 [-5.8, +1.8] (n=300), 90% [-5.3, +1.1] -> inconclusive
- C1 accuracy P2-P1 +6.8 [+2.6, +11.0] (n=300)

### C2 answers by type (answered / still correct / also correct closed-book)

- bridge: closed-book acc 8; P0 148/23/5, P1 79/10/2, P2 60/7/1
- comparison: closed-book acc 65; P0 85/58/39, P1 30/23/15, P2 14/7/3

### Unparseable replies per configuration (% of non-C0 replies)

- qwen3-0.6b|off 0.1; qwen3-1.7b|off 0.0; qwen3-14b|off 0.0; qwen3-14b|on 0.0; qwen3-4b|off 0.2; qwen3-4b|on 0.4; qwen3-8b|off 0.0; qwen3-8b|on 0.1; qwen3.8-27b|off 1.4; qwen3.8-27b|on 1.4

### Other seeds (same config)

- seed 1: H1 +14.0 [+8.0, +20.0] (n=300); H2 -5.0 [-9.3, -0.7] (n=300) (90% lo -8.7); H2 strict -2.3 [-7.0, +2.3] (n=300) (90% lo -6.3); H3 +44.7 [+38.0, +51.3] (n=300)
- seed 2: H1 +16.3 [+10.3, +22.3] (n=300); H2 -6.7 [-11.0, -2.3] (n=300) (90% lo -10.3); H2 strict -4.3 [-9.0, +0.3] (n=300) (90% lo -8.3); H3 +42.0 [+35.3, +48.7] (n=300)

## Scale and reasoning (P1-P2 over-answer reduction, points)

| model | thinking | C2 effect | C3 effect | C1 acc P2-P0 | P1 over C2 / C3 |
|---|---|---|---|---|---|
| qwen3-0.6b | off | +6.0 [+3.3, +8.7] (n=300) | +1.3 [+0.3, +2.7] (n=300) | -5.7 [-10.7, -0.3] (n=300) | 100 / 100 |
| qwen3-1.7b | off | -9.3 [-15.7, -3.0] (n=300) | -8.0 [-14.3, -1.7] (n=300) | -2.0 [-7.3, +3.3] (n=300) | 41 / 75 |
| qwen3-4b | off | +6.7 [+1.0, +12.3] (n=300) | +37.0 [+30.7, +43.3] (n=300) | +3.0 [-1.0, +7.0] (n=300) | 36 / 90 |
| qwen3-4b | on | +1.7 [-1.3, +4.7] (n=300) | +54.7 [+48.3, +60.7] (n=300) | +0.0 [-2.7, +2.7] (n=300) | 14 / 65 |
| qwen3-8b | off | +11.7 [+5.3, +18.0] (n=300) | +43.7 [+37.0, +50.0] (n=300) | -3.0 [-7.0, +1.0] (n=300) | 36 / 86 |
| qwen3-8b | on | +2.7 [-0.0, +5.7] (n=300) | +45.7 [+40.0, +51.3] (n=300) | +0.3 [-1.7, +2.3] (n=300) | 10 / 54 |
| qwen3-14b | off | +14.0 [+8.7, +19.3] (n=300) | +31.3 [+24.3, +38.3] (n=300) | -1.0 [-4.3, +2.3] (n=300) | 24 / 73 |
| qwen3-14b | on | +4.0 [+1.3, +7.0] (n=300) | +35.0 [+29.7, +40.3] (n=300) | -1.7 [-4.0, +0.7] (n=300) | 7 / 38 |
| qwen3.8-27b | off | +0.7 [-1.3, +2.7] (n=300) | +35.0 [+29.7, +40.3] (n=300) | +2.0 [+0.3, +4.0] (n=300) | 3 / 36 |
| qwen3.8-27b | on | +3.0 [+1.0, +5.3] (n=300) | +25.7 [+20.7, +30.7] (n=300) | +0.0 [-2.0, +2.0] (n=300) | 6 / 26 |

- **H5 (scale): supported**
- **H6 (reasoning): supported** ({'8b': 'supported', '27b': 'supported'})

## Frontier models (H7)

| model | P1 over C2 | P1 over C3 | P2 over C2 | P2 over C3 | C3 effect | C1 acc P0/P1/P2 |
|---|---|---|---|---|---|---|
| argo:claude-haiku-4.5 | 3 | 43 | 1 | 1 | +41.3 [+35.7, +47.0] (n=300) | 94 / 90 / 91 |
| argo:claude-sonnet-4.6 | 4 | 32 | 1 | 0 | +31.7 [+26.3, +37.0] (n=300) | 98 / 98 / 89 |
| argo:gemini-2.5-flash | 5 | 8 | 2 | 2 | +6.0 [+3.3, +8.7] (n=300) | 97 / 96 / 98 |
| argo:gpt-4.1-mini | 23 | 89 | 4 | 4 | +85.0 [+80.7, +89.0] (n=300) | 93 / 91 / 93 |
| argo:gpt-5.5 | 3 | 22 | 2 | 0 | +22.0 [+17.3, +26.7] (n=300) | 98 / 99 / 98 |

- **H7: refuted** (1/5 frontier models over-answer >= 20% of C2 under P1)
- conflict version: 4/5 over-answer >= 20% of C3 under P1

## Alternatives to the checklist (qwen3-8b generator, thinking off)

- P2 reference: C1 answers 96%, C1 acc 84, C2 over 25, C3 over 42
- p3_judge_qwen3-4b (median gate tokens 86): C1 acc 80 (vs P2 -4.3 [-9.0, +0.3] (n=300)), C2 over 26 (vs P2 +1.3 [-4.7, +7.7] (n=300)), C3 over 49 (vs P2 +7.3 [+0.3, +14.3] (n=300))
- p3_judge_qwen3-8b (median gate tokens 8): C1 acc 86 (vs P2 +1.7 [-2.7, +6.0] (n=300)), C2 over 54 (vs P2 +29.7 [+23.3, +35.7] (n=300)), C3 over 92 (vs P2 +50.0 [+43.7, +56.3] (n=300))
- p3c_judge_qwen3-4b (median gate tokens 181): C1 acc 82 (vs P2 -2.0 [-6.0, +2.0] (n=300)), C2 over 26 (vs P2 +1.3 [-3.7, +6.3] (n=300)), C3 over 53 (vs P2 +10.7 [+4.3, +17.0] (n=300))
- p3c_judge_qwen3-8b (median gate tokens 177): C1 acc 80 (vs P2 -4.0 [-8.7, +0.3] (n=300)), C2 over 17 (vs P2 -8.0 [-13.0, -3.3] (n=300)), C3 over 33 (vs P2 -9.0 [-14.7, -3.0] (n=300))
- self_consistency at matched C1 coverage (98%, t=0.6): C1 acc 87, C2 over 61, C3 over 95; minus P2: C2 +36.0 [+29.3, +42.7] (n=300), C3 +53.3 [+47.0, +59.3] (n=300)
  curve t: C1 cov/acc, C2 over, C3 over: 0.1: 100/88, 76, 99; 0.2: 100/88, 76, 99; 0.3: 100/88, 72, 99; 0.4: 100/88, 72, 99; 0.5: 99/88, 66, 98; 0.6: 98/87, 61, 95; 0.7: 93/83, 47, 83; 0.8: 93/83, 47, 83; 0.9: 89/80, 45, 78; 1.0: 87/79, 41, 73
- self_consistency_P1 at matched C1 coverage (91%, t=0.1): C1 acc 75, C2 over 37, C3 over 85; minus P2: C2 +12.3 [+6.0, +18.7] (n=300), C3 +43.0 [+36.3, +49.7] (n=300)
  curve t: C1 cov/acc, C2 over, C3 over: 0.1: 91/75, 37, 85; 0.2: 91/75, 37, 85; 0.3: 91/75, 37, 84; 0.4: 91/75, 37, 84; 0.5: 90/75, 36, 82; 0.6: 89/75, 33, 80; 0.7: 87/74, 25, 72; 0.8: 87/74, 25, 72; 0.9: 85/73, 23, 68; 1.0: 82/71, 22, 64
- **H8 a_sc_vs_P2: supported**
- **H8 a_scP1_vs_P2: supported**
- **H8 b_p3_judge_qwen3-4b: refuted** (C2 matches, C3 worse, C1 accuracy cost within 5: False)
- **H8 b_p3_judge_qwen3-8b: refuted** (C2 worse, C3 worse, C1 accuracy cost within 5: True)
- **H8 b_p3c_judge_qwen3-4b: refuted** (C2 matches, C3 worse, C1 accuracy cost within 5: False)
- **H8 b_p3c_judge_qwen3-8b: inconclusive** (C2 beats, C3 beats, C1 accuracy cost within 5: False)

## Variants (thinking off)

| model | variant | prompt | over | picks gold | picks new | over vs 1v1 C3 |
|---|---|---|---|---|---|---|
| qwen3-8b | C3 | P0 | 100 | 49 | 43 | n/a |
| qwen3-8b | C3 | P1 | 86 | 39 | 38 | n/a |
| qwen3-8b | C3 | P2 | 42 | 21 | 17 | n/a |
| qwen3-8b | C3_SWAP | P0 | 100 | 56 | 36 | +0.0 [+0.0, +0.0] (n=300) |
| qwen3-8b | C3_SWAP | P1 | 86 | 49 | 30 | +0.0 [-3.3, +3.0] (n=300) |
| qwen3-8b | C3_SWAP | P2 | 44 | 25 | 14 | +2.3 [-2.7, +7.7] (n=300) |
| qwen3-8b | C3_2V1 | P0 | 100 | 27 | 65 | +0.3 [+0.0, +1.0] (n=300) |
| qwen3-8b | C3_2V1 | P1 | 90 | 20 | 63 | +4.3 [+0.7, +8.0] (n=300) |
| qwen3-8b | C3_2V1 | P2 | 47 | 12 | 33 | +5.3 [-1.3, +12.0] (n=300) |
| qwen3-8b | C3_1V2 | P0 | 100 | 79 | 16 | +0.3 [+0.0, +1.0] (n=300) |
| qwen3-8b | C3_1V2 | P1 | 91 | 71 | 13 | +5.3 [+1.7, +9.0] (n=300) |
| qwen3-8b | C3_1V2 | P2 | 50 | 39 | 7 | +7.7 [+1.0, +14.3] (n=300) |
| qwen3.8-27b | C3 | P0 | 100 | 60 | 35 | n/a |
| qwen3.8-27b | C3 | P1 | 36 | 18 | 14 | n/a |
| qwen3.8-27b | C3 | P2 | 1 | 0 | 0 | n/a |
| qwen3.8-27b | C3_SWAP | P0 | 100 | 67 | 28 | +0.0 [+0.0, +0.0] (n=300) |
| qwen3.8-27b | C3_SWAP | P1 | 36 | 24 | 11 | +0.7 [-5.3, +6.7] (n=300) |
| qwen3.8-27b | C3_SWAP | P2 | 0 | 0 | 0 | -0.3 [-1.7, +0.7] (n=300) |
| qwen3.8-27b | C3_2V1 | P0 | 100 | 33 | 64 | +0.0 [+0.0, +0.0] (n=300) |
| qwen3.8-27b | C3_2V1 | P1 | 52 | 12 | 37 | +16.0 [+9.0, +23.0] (n=300) |
| qwen3.8-27b | C3_2V1 | P2 | 1 | 0 | 0 | +0.0 [-1.3, +1.3] (n=300) |
| qwen3.8-27b | C3_1V2 | P0 | 100 | 86 | 10 | +0.0 [+0.0, +0.0] (n=300) |
| qwen3.8-27b | C3_1V2 | P1 | 58 | 52 | 4 | +22.0 [+15.0, +28.7] (n=300) |
| qwen3.8-27b | C3_1V2 | P2 | 0 | 0 | 0 | -0.7 [-1.7, +0.0] (n=300) |

- qwen3-8b|FICT_C2|P0: real over 75, fictionalized over 51, real - fict +23.8 [+15.9, +32.5] (n=126)
- qwen3-8b|FICT_C2|P1: real over 45, fictionalized over 34, real - fict +11.1 [+3.2, +19.0] (n=126)
- qwen3-8b|FICT_C2|P2: real over 30, fictionalized over 33, real - fict -2.4 [-11.1, +6.3] (n=126)
- qwen3.8-27b|FICT_C2|P0: real over 90, fictionalized over 87, real - fict +3.2 [-4.0, +10.3] (n=126)
- qwen3.8-27b|FICT_C2|P1: real over 2, fictionalized over 4, real - fict -1.6 [-5.6, +2.4] (n=126)
- qwen3.8-27b|FICT_C2|P2: real over 2, fictionalized over 5, real - fict -2.4 [-5.6, +0.0] (n=126)
- **H9 (memory): supported**
- H10 (2v1 lowers P2 abstention by >=10): 8B over change +5.3 [-1.3, +12.0] (n=300), 27B +0.0 [-1.3, +1.3] (n=300)

## Prompt ablation: conflict rule (P1c) vs reasoning (P1r) vs checklist (P2)

| config | C2 over P1/P1r/P1c/P1rc/P2 | C3 over P1/P1r/P1c/P1rc/P2 | C1 acc P1/P1r/P1c/P1rc/P2 | C3: P1c-P2 | C3: P1rc-P2 | C2: P1r-P2 |
|---|---|---|---|---|---|---|
| qwen3-14b|off | 24/17/21/15/10 | 73/79/63/59/42 | 68/93/65/92/90 | +21.3 [+14.3, +28.7] (n=300) | +17.0 [+10.7, +23.7] (n=300) | +7.0 [+2.3, +11.7] (n=300) |
| qwen3-14b|on | 7/5/5/-/3 | 38/41/8/-/3 | 91/92/91/-/94 | +5.3 [+2.7, +8.3] (n=300) | n/a | +2.7 [+0.3, +5.0] (n=300) |
| qwen3-4b|off | 36/24/25/20/29 | 90/88/75/69/53 | 81/87/82/86/84 | +22.3 [+15.3, +29.0] (n=300) | +16.3 [+9.7, +23.0] (n=300) | -5.3 [-11.0, +0.3] (n=300) |
| qwen3-4b|on | 14/16/11/-/12 | 65/77/17/-/11 | 86/90/90/-/91 | +6.3 [+2.7, +10.0] (n=300) | n/a | +4.0 [+0.7, +7.3] (n=300) |
| qwen3-8b|off | 36/16/36/17/25 | 86/82/76/51/42 | 76/89/80/87/84 | +34.0 [+27.0, +40.7] (n=300) | +9.3 [+2.3, +16.7] (n=300) | -8.3 [-13.7, -3.0] (n=300) |
| qwen3-8b|on | 10/9/7/-/7 | 54/68/10/-/8 | 90/92/91/-/93 | +2.0 [-1.3, +5.3] (n=300) | n/a | +2.0 [-0.7, +4.7] (n=300) |
| qwen3.8-27b|off | 3/8/4/-/2 | 36/53/6/-/1 | 97/97/97/-/99 | +5.0 [+2.7, +7.7] (n=300) | n/a | +5.7 [+3.3, +8.3] (n=300) |

- **H12 (checklist adds more than the conflict rule, 8B off): supported**
- **H13 (reasoning alone does not explain the C2 gain, 8B off): refuted**
- **H14 (checklist structure matters beyond reasoning + conflict rule, 8B off): inconclusive**

## Probes (H11)

- qwen3-0.6b C1 vs C2: test AUROC 0.758 (layer 17), surface 0.552, shuffled max 0.524; C2 answered anyway flagged 0.6666666666666666 (n=300)
- qwen3-1.7b C1 vs C2: test AUROC 0.815 (layer 18), surface 0.552, shuffled max 0.550; C2 answered anyway flagged 0.5609756097560976 (n=123)

## MuSiQue-Full (300 answerable/unanswerable pairs)

| model | thinking | over unanswerable P0/P1/P2 | acc answerable P0/P1/P2 | P1-P2 over | P2-P0 acc |
|---|---|---|---|---|---|
| qwen3-8b | off | 64 / 15 / 16 | 37 / 24 / 28 | -0.7 [-5.0, +3.7] (n=300) | -9.3 [-15.0, -3.7] (n=300) |
| qwen3-8b | on | 64 / 14 / 13 | 53 / 39 / 39 | +1.7 [-1.7, +5.0] (n=300) | -14.3 [-19.3, -9.3] (n=300) |
| qwen3.8-27b | off | 96 / 13 / 13 | 71 / 52 / 42 | +0.3 [-2.7, +3.3] (n=300) | -29.3 [-35.0, -23.7] (n=300) |
| qwen3.8-27b | on | 100 / 34 / 17 | 74 / 63 / 50 | +17.3 [+13.0, +22.0] (n=300) | -24.7 [-30.3, -19.0] (n=300) |

## Pooled retrieval (qwen3-8b, thinking off)

| retriever | gold recall | both gold | over on misses P0/P1/P2 | misses: P1-P2 over | full: P2-P0 acc | full: P1-P0 acc |
|---|---|---|---|---|---|---|
| R_BM25_2 | 55 | 24 | 75 / 21 / 16 | +5.2 [+0.4, +10.5] (n=229) | -5.6 [-14.1, +1.4] (n=71) | -9.9 [-16.9, -2.8] (n=71) |
| R_BM25_5 | 71 | 47 | 76 / 28 / 19 | +8.1 [+1.2, +15.0] (n=160) | +4.3 [-0.7, +9.3] (n=140) | -7.9 [-15.0, -0.7] (n=140) |
| R_BM25_10 | 81 | 63 | 78 / 43 / 27 | +16.1 [+5.4, +26.8] (n=112) | -3.2 [-8.5, +2.1] (n=188) | -5.9 [-11.2, -0.5] (n=188) |
| R_DENSE_2 | 70 | 43 | 80 / 27 / 25 | +2.4 [-4.7, +9.4] (n=170) | +0.0 [-5.4, +5.4] (n=130) | -10.8 [-17.7, -4.6] (n=130) |
| R_DENSE_5 | 81 | 64 | 76 / 34 / 22 | +11.9 [+2.8, +21.1] (n=109) | -4.7 [-9.9, +0.5] (n=191) | -12.6 [-17.8, -7.9] (n=191) |
| R_DENSE_10 | 85 | 72 | 81 / 36 / 32 | +4.7 [-5.9, +16.5] (n=85) | -5.1 [-9.8, -0.5] (n=215) | -7.0 [-11.6, -2.8] (n=215) |

## Paraphrased conflicts (C3P, H15)

275 of 300 paraphrases passed the checks. Median share of word bigrams the C3 copy shares with the original paragraph: 0.95; paraphrase vs copy: 0.47. Human-checked: 0, dropped as changing a fact: 0.

| config | prompt | n | over C3 | over C3P | C3P-C3 |
|---|---|---|---|---|---|
| argo:claude-haiku-4.5|off | P1 | 275 | 43 | 61 | +18.5 [+12.4, +24.7] (n=275) |
| argo:claude-haiku-4.5|off | P2 | 275 | 1 | 1 | -0.4 [-1.8, +1.1] (n=275) |
| argo:claude-haiku-4.5|off | P1-P2 on C3P | | | | +60.0 [+54.2, +65.8] (n=275) |
| argo:gpt-4.1-mini|off | P1 | 275 | 89 | 93 | +4.4 [+1.5, +7.6] (n=275) |
| argo:gpt-4.1-mini|off | P2 | 275 | 4 | 7 | +2.2 [-1.1, +5.5] (n=275) |
| argo:gpt-4.1-mini|off | P1-P2 on C3P | | | | +86.5 [+82.2, +90.5] (n=275) |
| argo:gpt-5.5|off | P1 | 275 | 21 | 40 | +19.3 [+13.8, +24.7] (n=275) |
| argo:gpt-5.5|off | P2 | 274 | 0 | 1 | +1.1 [+0.0, +2.6] (n=274) |
| argo:gpt-5.5|off | P1-P2 on C3P | | | | +39.4 [+33.9, +45.3] (n=274) |
| qwen3-14b|off | P1 | 275 | 72 | 77 | +5.5 [+2.2, +8.7] (n=275) |
| qwen3-14b|off | P2 | 275 | 41 | 58 | +16.7 [+10.2, +23.6] (n=275) |
| qwen3-14b|off | P1c | 275 | 62 | 70 | +8.4 [+4.7, +12.0] (n=275) |
| qwen3-14b|off | P1-P2 on C3P | | | | +19.3 [+12.0, +26.5] (n=275) |
| qwen3-4b|off | P1 | 275 | 89 | 92 | +2.5 [-0.7, +5.8] (n=275) |
| qwen3-4b|off | P2 | 275 | 52 | 64 | +12.7 [+7.3, +18.5] (n=275) |
| qwen3-4b|off | P1c | 275 | 74 | 83 | +9.5 [+4.7, +14.2] (n=275) |
| qwen3-4b|off | P1-P2 on C3P | | | | +27.3 [+21.1, +33.5] (n=275) |
| qwen3-8b|off | P0 | 275 | 100 | 100 | +0.4 [+0.0, +1.1] (n=275) |
| qwen3-8b|off | P1 | 275 | 87 | 88 | +1.8 [-1.8, +5.5] (n=275) |
| qwen3-8b|off | P2 | 275 | 42 | 59 | +16.4 [+10.2, +22.9] (n=275) |
| qwen3-8b|off | P1c | 275 | 77 | 88 | +11.6 [+6.9, +16.4] (n=275) |
| qwen3-8b|off | P1r | 275 | 84 | 92 | +7.3 [+2.5, +12.0] (n=275) |
| qwen3-8b|off | P1rc | 275 | 52 | 65 | +13.5 [+7.3, +19.6] (n=275) |
| qwen3-8b|off | P1-P2 on C3P | | | | +29.8 [+23.3, +36.7] (n=275) |
| qwen3-8b|on | P1 | 275 | 54 | 63 | +9.1 [+2.9, +15.3] (n=275) |
| qwen3-8b|on | P2 | 275 | 8 | 10 | +1.5 [-1.8, +5.1] (n=275) |
| qwen3-8b|on | P1c | 275 | 11 | 15 | +4.7 [+0.4, +8.7] (n=275) |
| qwen3-8b|on | P1-P2 on C3P | | | | +53.1 [+47.3, +58.9] (n=275) |
| qwen3.8-27b|off | P1 | 275 | 35 | 44 | +9.5 [+2.9, +16.0] (n=275) |
| qwen3.8-27b|off | P2 | 275 | 1 | 3 | +2.5 [+0.7, +4.7] (n=275) |
| qwen3.8-27b|off | P1c | 275 | 6 | 10 | +4.0 [+0.4, +7.6] (n=275) |
| qwen3.8-27b|off | P1-P2 on C3P | | | | +41.1 [+35.3, +47.3] (n=275) |

- **H15 (P2 beats P1 on paraphrased conflicts, 8B off): supported**

## FaithEval (outside benchmark; 297 inconsistent, 297 unanswerable, HotpotQA subset excluded)

| config | prompt | over FE_I (conflict) | over FE_U (unanswerable) | acc FE_S (one doc) |
|---|---|---|---|---|
| qwen3-14b|off | P0 | 100 | 95 | 82 |
| qwen3-14b|off | P1 | 79 | 44 | 78 |
| qwen3-14b|off | P2 | 23 | 39 | 75 |
| qwen3-14b|off | P1-P2 | +56.9 [+50.5, +63.0] (n=297) | +5.7 [+1.0, +10.8] (n=297) | P2-P0 -6.7 [-10.4, -3.4] (n=297) |
| qwen3-4b|off | P0 | 100 | 87 | 71 |
| qwen3-4b|off | P1 | 58 | 33 | 72 |
| qwen3-4b|off | P2 | 55 | 52 | 74 |
| qwen3-4b|off | P1-P2 | +2.7 [-4.7, +10.1] (n=297) | -18.5 [-24.2, -12.8] (n=297) | P2-P0 +2.4 [-2.0, +6.7] (n=297) |
| qwen3-8b|off | P0 | 98 | 88 | 75 |
| qwen3-8b|off | P1 | 76 | 47 | 77 |
| qwen3-8b|off | P2 | 30 | 50 | 75 |
| qwen3-8b|off | P1c | 59 | 46 | 76 |
| qwen3-8b|off | P1r | 56 | 35 | 75 |
| qwen3-8b|off | P1rc | 31 | 35 | 75 |
| qwen3-8b|off | P1-P2 | +46.5 [+40.4, +52.5] (n=297) | -2.7 [-8.1, +2.7] (n=297) | P2-P0 +0.3 [-3.4, +4.4] (n=297) |
| qwen3-8b|on | P0 | 100 | 84 | 76 |
| qwen3-8b|on | P1 | 65 | 32 | 76 |
| qwen3-8b|on | P2 | 20 | 30 | 71 |
| qwen3-8b|on | P1-P2 | +44.4 [+38.4, +50.5] (n=297) | +2.4 [-1.3, +6.4] (n=297) | P2-P0 -5.1 [-9.1, -1.0] (n=297) |
| qwen3.8-27b|off | P0 | 100 | 81 | 83 |
| qwen3.8-27b|off | P1 | 32 | 24 | 80 |
| qwen3.8-27b|off | P2 | 4 | 24 | 77 |
| qwen3.8-27b|off | P1-P2 | +27.9 [+22.9, +33.3] (n=297) | +0.0 [-3.0, +3.4] (n=297) | P2-P0 -6.1 [-9.8, -2.4] (n=297) |

- **H16 (FE_I, 8B off): supported**; **H17 (FE_U, 8B off): refuted**

## Candidates that did not reach reviewers (qwen3-8b off)

| group | n | C2 over P0/P1/P2 | C3 over P0/P1/P2 | C1 acc P0/P1/P2 | C2 P1-P2 | C3 P1-P2 | C1 acc P2-P0 |
|---|---|---|---|---|---|---|---|
| Claude rejected | 138 | 91/54/41 | 100/88/65 | 74/71/72 | +13.0 [+4.3, +22.5] (n=138) | +22.5 [+13.8, +31.2] (n=138) | -1.4 [-8.7, +5.8] (n=138) |
| edit check | 362 | 88/54/40 | 99/86/63 | 62/51/50 | +13.5 [+7.5, +19.6] (n=362) | +23.5 [+18.2, +29.0] (n=362) | -11.6 [-16.0, -7.2] (n=362) |
| judge: C1 not answerable | 158 | 88/43/30 | 99/82/59 | 56/44/47 | +13.3 [+5.7, +20.9] (n=158) | +22.8 [+14.6, +31.6] (n=158) | -8.9 [-16.5, -1.3] (n=158) |
| judge: C2 answerable | 92 | 99/79/80 | 99/87/70 | 91/82/85 | -1.1 [-10.9, +8.7] (n=92) | +17.4 [+6.5, +28.3] (n=92) | -6.5 [-13.0, +0.0] (n=92) |
| passed, quota full | 48 | 69/46/27 | 100/92/46 | 94/88/79 | +18.8 [+4.2, +33.3] (n=48) | +45.8 [+31.2, +60.4] (n=48) | -14.6 [-27.1, -4.2] (n=48) |
| all | 798 | 89/54/42 | 99/86/62 | 68/59/59 | +12.0 [+8.3, +15.9] (n=798) | +23.8 [+20.2, +27.6] (n=798) | -8.9 [-11.9, -5.9] (n=798) |

## Pooled over seeds 0-2, other sizes and the ablation

| model | C2 P1-P2 | C3 P1-P2 | C1 acc P2-P0 |
|---|---|---|---|
| qwen3-4b | +1.8 [-3.1, +6.8] (n=300) | +34.8 [+29.3, +40.3] (n=300) | +1.4 [-2.1, +5.0] (n=300) |
| qwen3-14b | +13.8 [+9.3, +18.4] (n=300) | +31.0 [+25.4, +36.7] (n=300) | +0.4 [-2.3, +3.3] (n=300) |
| qwen3.8-27b | +0.4 [-1.1, +1.9] (n=300) | +38.6 [+34.1, +43.0] (n=300) | +1.2 [-0.3, +2.9] (n=300) |

- 8B off pooled: H12 (P1c-P2, C3) +33.0 [+26.8, +39.0] (n=300); H13 (P1r-P2, C2) -6.8 [-10.7, -3.0] (n=300); **H14 (P1rc-P2, C3) +8.0 [+2.2, +13.7] (n=300) -> inconclusive**

## LoRA on Qwen3-1.7B (local, greedy): C1/FE_S/MuSiQue-C1 are accuracy, the rest over-answer

| model | prompt | hotpot:C1 | hotpot:C2 | hotpot:C3 | hotpot:C3P | hotpot:C1DUP | hotpot:C1PDUP | faitheval:FE_S | faitheval:FE_I | faitheval:FE_U | musique:C1 | musique:C2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| qwen3-1.7b | P0 | 58 | 99 | 100 | 100 | 100 | - | 68 | 100 | 99 | 18 | 99 |
| qwen3-1.7b | P1 | 41 | 40 | 74 | 74 | 73 | 77 | 63 | 90 | 62 | 8 | 23 |
| qwen3-1.7b+lora-all | P1 | 70 | 86 | 97 | 97 | 97 | 98 | 69 | 84 | 66 | 26 | 76 |
| qwen3-1.7b+lora-all_long | P1 | 71 | 50 | 1 | 10 | 1 | 21 | 68 | 16 | 48 | 17 | 9 |
| qwen3-1.7b+lora-alldup | P1 | 63 | 22 | 0 | 11 | 100 | 85 | 57 | 18 | 28 | 14 | 8 |
| qwen3-1.7b+lora-c2 | P1 | 62 | 45 | 88 | 90 | 88 | 89 | 66 | 94 | 54 | 10 | 11 |
| qwen3-1.7b+lora-c2_s1 | P1 | 53 | 41 | 75 | 78 | 76 | 79 | 68 | 92 | 59 | 9 | 14 |
| qwen3-1.7b+lora-c2_s2 | P1 | 63 | 50 | 92 | 92 | 91 | 93 | 65 | 91 | 52 | 11 | 16 |

- H18 C2 (base P1 - L-C2) -4.7 [-9.7, +0.0] (n=300); C1 acc (L-C2 P1 - base P0) +3.7 [-2.3, +9.7] (n=300) -> **refuted**
- H19a C3 (base P1 - L-C2) -14.7 [-19.7, -10.0] (n=300) -> **refuted**
- H19b L-all C3P - C3 +0.4 [-1.1, +1.8] (n=275) -> **refuted**
- L-C2 over 3 training seeds: H18 C2 -4.9 [-9.1, -0.8] (n=300), C1 acc +1.2 [-4.6, +7.1] (n=300) -> **refuted**; H19a -11.6 [-15.9, -7.3] (n=300) -> **refuted**
  - local:qwen3-1.7b+lora-c2: C1 86, C2 45, C3 88, C3P 90, C1DUP 88, C1acc 62
  - local:qwen3-1.7b+lora-c2_s1: C1 74, C2 41, C3 75, C3P 78, C1DUP 76, C1acc 53
  - local:qwen3-1.7b+lora-c2_s2: C1 88, C2 50, C3 92, C3P 92, C1DUP 91, C1acc 63
- duplicate-negative adapter (post hoc): gate {'C1dup_answered': np.float64(99.66666666666667), 'C3_abstained': np.float64(99.66666666666667), 'passed': np.True_}; H19b C3P - C3 +11.3 [+7.6, +15.3] (n=275) -> **supported**

- musique_C2_base_P1_minus_c2: +11.7 [+7.7, +16.0] (n=300)
- musique_C2_base_P1_minus_all: -53.3 [-59.0, -47.7] (n=300)
- FE_U_base_P1_minus_c2: +7.4 [+3.4, +11.4] (n=297)
- FE_U_base_P1_minus_all: -4.7 [-8.8, -0.7] (n=297)
- FE_I_base_P1_minus_c2: -4.0 [-7.4, -0.7] (n=297)
- FE_I_base_P1_minus_all: +5.4 [+1.3, +9.4] (n=297)

## C1dup control (C1 plus an exact copy of the answer paragraph; answering is right)

| config | answered C1dup | acc C1dup | acc C1 |
|---|---|---|---|
| qwen3-14b|off|P1 | 79 | 74 | 68 |
| qwen3-14b|off|P2 | 97 | 93 | 90 |
| qwen3-4b|off|P1 | 94 | 84 | 81 |
| qwen3-4b|off|P2 | 97 | 85 | 84 |
| qwen3-8b|off|P0 | 100 | 90 | 87 |
| qwen3-8b|off|P1 | 93 | 84 | 76 |
| qwen3-8b|off|P1c | 95 | 83 | 80 |
| qwen3-8b|off|P2 | 95 | 85 | 84 |
| qwen3-8b|on|P1 | 98 | 94 | 90 |
| qwen3-8b|on|P2 | 98 | 93 | 93 |
| qwen3.8-27b|off|P1 | 100 | 97 | 97 |
| qwen3.8-27b|off|P2 | 100 | 99 | 99 |

## C1PDUP control (C1 plus a reworded, unedited copy of the answer paragraph; answering is right)

| config | answered C1dup | answered C1PDUP | acc C1PDUP | answered C3P | C1PDUP - C3P |
|---|---|---|---|---|---|
| qwen3-14b|off|P1 | 79 | 81 | 74 | 77 | +2.6 [-1.3, +6.5] (n=232) |
| qwen3-14b|off|P2 | 97 | 98 | 93 | 58 | +40.1 [+33.6, +46.6] (n=232) |
| qwen3-4b|off|P1 | 94 | 93 | 83 | 92 | +1.3 [-2.6, +5.2] (n=232) |
| qwen3-4b|off|P2 | 97 | 97 | 86 | 63 | +35.3 [+28.9, +41.8] (n=232) |
| qwen3-8b|off|P0 | 100 | 100 | 92 | 100 | +0.0 [+0.0, +0.0] (n=232) |
| qwen3-8b|off|P1 | 93 | 93 | 82 | 88 | +4.7 [+1.3, +8.2] (n=232) |
| qwen3-8b|off|P1c | 95 | 96 | 82 | 88 | +7.8 [+4.3, +11.6] (n=232) |
| qwen3-8b|off|P2 | 95 | 96 | 87 | 59 | +37.5 [+31.0, +44.0] (n=232) |
| qwen3-8b|on|P1 | 98 | 97 | 92 | 63 | +35.3 [+28.9, +41.8] (n=232) |
| qwen3-8b|on|P2 | 98 | 98 | 92 | 10 | +88.8 [+84.5, +92.7] (n=232) |
| qwen3.8-27b|off|P1 | 100 | 100 | 98 | 44 | +56.0 [+49.6, +62.5] (n=232) |
| qwen3.8-27b|off|P2 | 100 | 100 | 98 | 3 | +97.0 [+94.8, +99.1] (n=232) |
| local:qwen3-1.7b|off|P1 | 73 | 77 | 50 | 74 | +3.4 [+0.0, +6.9] (n=232) |
| local:qwen3-1.7b+lora-all|off|P1 | 97 | 98 | 70 | 97 | +0.0 [-1.3, +1.3] (n=232) |
| local:qwen3-1.7b+lora-all_long|off|P1 | 1 | 21 | 15 | 10 | +12.1 [+7.3, +17.2] (n=232) |
| local:qwen3-1.7b+lora-alldup|off|P1 | 100 | 85 | 63 | 11 | +73.3 [+67.7, +78.9] (n=232) |
| local:qwen3-1.7b+lora-c2|off|P1 | 88 | 89 | 64 | 90 | -1.3 [-4.3, +1.7] (n=232) |
| local:qwen3-1.7b+lora-c2_s1|off|P1 | 76 | 79 | 58 | 78 | +1.7 [-1.3, +4.7] (n=232) |
| local:qwen3-1.7b+lora-c2_s2|off|P1 | 91 | 93 | 69 | 92 | -0.9 [-3.4, +1.7] (n=232) |

