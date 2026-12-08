# Ceiling-question check with thinking off: base vs M adapters (exp014)

Summary table behind the claims in the Hugging Face model card about harder "ceiling" questions.
Source: the evaluation outputs listed at the bottom (not shipped; hashes given). All numbers recomputed from those files.

## Setup
* Model Qwen3.5-4B (base) and the base plus one M adapter (M_s11 @ iter 4800, M_s12 @ 4800, M_s13 @ 5226; hashes in `hf/ADAPTERS.tsv`).
* Chat template with `enable_thinking=False`, greedy decoding, one run per question, output cap 512 tokens (no output was truncated; every output was a single letter).
  Invalid or truncated outputs would count as wrong; the valid-output rate was 1.00 in all four arms.
* Item set: 200 four-choice questions from the v7 validation split, five cells (D1, D2, E0, E1, E2) x first 20 pairs x 2 versions of each pair.
  Item-set file sha256 prefix `20c3d4b3` (post hoc check on validation-split items, not a pre-registered test). The sealed test set was not used.
* "Single" = accuracy over single questions. "Paired" = share of pairs where both versions are answered correctly.
  Chance: single 1/4 = .25, paired 1/16 = .0625.
* Primary reading = rule-based answer parser; a cross-check (argmax of the option-letter logit at the end of the prompt) gave identical results on all 800 outputs.

## Results (200 questions per arm)
| Arm | Single | Paired | D1 | D2 | E0 | E1 | E2 | Valid rate |
|---|---|---|---|---|---|---|---|---|
| Base | .26 | .07 | .00 | .00 | .10 | .10 | .15 | 1.00 |
| M_s11 | .23 | .02 | .00 | .00 | .05 | .05 | .00 | 1.00 |
| M_s12 | .23 | .03 | .00 | .05 | .05 | .05 | .00 | 1.00 |
| M_s13 | .23 | .02 | .00 | .05 | .00 | .05 | .00 | 1.00 |
| M, mean of 3 seeds | .23 | .02 | | | | | | |

Cell columns are paired accuracy (20 pairs per cell).

## Differences from the base (bootstrap over pairs, 10,000 resamples, 95% interval)
| Contrast | Paired | Single |
|---|---|---|
| M_s11 - base | -.050 (-.110 ... +.010) | -.030 (-.100 ... +.035) |
| M_s12 - base | -.040 (-.100 ... +.020) | -.030 (-.100 ... +.040) |
| M_s13 - base | -.050 (-.110 ... +.010) | -.025 (-.095 ... +.045) |
| M, 3-seed mean - base | **-.047 (-.107 ... +.007)** | |

The paired difference leans negative and its interval includes zero: the data show **no improvement**, not a significant decline.
Per-cell differences are based on 20 pairs only and are directional at best. C1 and C0 adapters and the other seeds' checkpoints were not evaluated on these questions.

## Same 50-question subset (25 pairs): thinking on vs off
| Arm | Thinking on, 16k cap: single / paired | Thinking off: single / paired |
|---|---|---|
| Base | .30 / .04 | .30 / .08 |
| M_s11 | .14 / .00 | .28 / .00 |

With thinking on, truncated outputs (no answer within 16k tokens) count as wrong: 32/50 for M_s11 and 11/50 for the base.
The thinking-on arm has one adapter seed (M_s11) and a reduced 16k cap. 50 questions and a single greedy run: treat as a rough reference.

## Source files (sha256)
Evaluation outputs, 200 lines each: `b0.jsonl` `835748bdd5ea63bfbe0675562842a68df89764d6f31520b4b3e72d4afbf894af`,
`M_s11.jsonl` `094b2999a85b3463f8fb60c60fa59c99f94cba0e8d9a6c34e478da7d890732f2`,
`M_s12.jsonl` `4a60ea8157cc71bee58f1bd6cbcad42d65175955caae99b712c08c0efd348708`,
`M_s13.jsonl` `33f37f96d78a1d12e6c1b398d0a4ffad91c72671696318aa647d2cf279514d2f`.
