---
license: apache-2.0
base_model: Qwen/Qwen3.5-4B
tags: [lora, theory-of-mind, research-artifact]
---

# DRAFT — LoRA adapters of the exp014a training probe (Qwen3.5-4B, trained and used WITHOUT thinking)

**Status: draft, nothing has been uploaded.** Repository: `https://github.com/jiada00/tom-shortcut-audit` · Paper: `PAPER_URL_TBD` · Author: Jiada Zhao (Independent Researcher; ORCID 0009-0004-3602-3770), paper@zhaojiada.com

These are research artifacts from a pre-registered supervised fine-tuning probe in the paper
*Auditing Higher-Order Theory-of-Mind Items for Shortcuts*. They are **not** a recommended model for any task.

## Base model

Qwen3.5-4B (instruct), Apache-2.0. Obtained from ModelScope; the downloaded revision was not recorded (**待核**), but both shards are byte-identical to Hugging Face `Qwen/Qwen3.5-4B` at revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` (checked 2026-12-08),
so the base is identified by weight hashes (sha256):
`model.safetensors-00001-of-00002` `26a93f066e1916adb13453dae5a0c707c0fbc71299ed98779571a907b8e74c61`,
`model.safetensors-00002-of-00002` `cb544bd9bfae93dc59b0f22b292f5933573854a7f9b97835c67060d7d910e188`.

## Training

LoRA (rank 16, scale 2.0, dropout .05) on the last 16 layers, lr 5e-5, micro-batch 2 x accumulation 4,
5,226 micro-batches (about 1,306 optimiser steps), maximum sequence 1,024 tokens, prompt tokens masked,
`mlx-lm 0.32.2` on one Apple M5 / 48 GB, `enable_thinking=False` throughout (training prompts end at the non-thinking
generation prompt). Config: `_build/lora/lora_cfg.yaml` in the code repository. Seeds 11, 12, 13.
Training data are our own generated items (no third-party text); file hashes (sha256, uncompressed):

| Condition | file | sha256 |
|---|---|---|
| M | train | `68ebcc4c8fc1977c66b257e79f54c96535926fb660ad0aeaeb266fa53ded4fb2` |
| M | valid | `5c0588eb85f6f48d8823f345b8545a333fa6b1463508cc17291e4393a4e2da34` |
| C1 | train | `c0a36c8ae4b30013b4b6152f5823c569b482d4edaeff625fe465b19883664c31` |
| C1 | valid | `885f477817d89e6d0ed29308320804b709250dbd46d576444067b24449d9c072` |
| C0 | train | `9f936647cf676b4df1406d26d2493ebb17e231b99ae2740f0bb67347fafc6461` |
| C0 | valid | `479c59c4d277f38e496b3f2f69f0f5c495e9e72f3004e85b33bf78a14b8dd823` |
| C2 | train | `008b3c8c244d1d6f24aae47bd419ce18cf0c84d53f7357d488465e266009e5cc` |
| C2 | valid | `a35b88f81a007cf14493218c7debbcc9de680b3d0ca8988f065711be0c0ca07e` |
| N0 | train | `042600d00f57de48f6465c818f0491068fca6e867a77fd5ca68cac0cd111a5c0` |
| N0 | valid | `8dcae5909763ccad98f5336c77412d2ff5bfca1f5189a006248c45f99ad05843` |

## Selected checkpoints (weights not yet released)

The checkpoint of each run was chosen on the development set by the pre-registered rule (see `PREREGISTRATIONS.md`, exp014; the selection file `selected.json` is a cache file and is not shipped, the selected iterations are listed below);
"iter" counts micro-batches as mlx-lm does. Valid seeds: M 3, C1 3, C0 2 (N0 and C2 had no eligible checkpoint;
one C0 seed was excluded by the pre-registered rule). Hashes are in `ADAPTERS.tsv`.

| Adapter | iter | file | bytes | sha256 |
|---|---|---|---|---|
| M_s11 | 4800 | `0004800_adapters.safetensors` | 64961208 | `01426452294386af1d1c98d12687e6c404f633569affbf3613b1ece759123608` |
| M_s12 | 4800 | `0004800_adapters.safetensors` | 64961208 | `97191295688aadb69fef955e426d49525276f970153d4187f152ad897bdd2f1e` |
| M_s13 | 5226 | `adapters.safetensors` | 64961208 | `017fe70c95ac30186115c4e1b5abfcf0f0267fb217e87bf767f2b242dc03af79` |
| C1_s11 | 5226 | `adapters.safetensors` | 64961208 | `570fdd8a5c13098dab56e8984db922edf5224c6f828f71e701efea62c4801eae` |
| C1_s12 | 4800 | `0004800_adapters.safetensors` | 64961208 | `0c615fba52d1ec249a2e6801d4461c155bf1dd943297ad19bd10c89eb4ae6887` |
| C1_s13 | 5226 | `adapters.safetensors` | 64961208 | `286d261b85d5da1ba5e2e43a351e81f8fa1954083bbe8ca0a3a223cfb1590cdc` |
| C0_s11 | 4800 | `0004800_adapters.safetensors` | 64961208 | `4137155d1bc87397faff67a87d14f1264bba4ea9b0765ad37eb31ca9fbe62208` |
| C0_s12 | 4800 | `0004800_adapters.safetensors` | 64961208 | `5e5daea2f25ed048ffecdc5dc7234bd6a894288988918f6d6f9c6406a2fb17b0` |

Conditions: **M** multi-task belief mix, **C1** 60% belief + 40% control questions, **C0** control questions only.
Pre-registration: `PREREGISTRATIONS.md` (exp014), link `PREREG_URL_TBD`.

## Intended use and limitations (read before using)

* **Only in-distribution gains.** The gains are measured on the generator's own held-out mechanism and matched
  discrimination groups (paper Table 6). On harder, longer "ceiling" questions the adapters did **not** help: with
  thinking off, 200 questions, paired accuracy base .07 vs M .02 (difference -.047, 95% interval -.107 to +.007);
  single-question accuracy .26 vs .23, around the 4-choice chance level .25 (`records/exp014-lora-belief/ceiling-summary.md`).
* **Thinking-on is worse.** The adapters were trained without thinking. Evaluated with thinking on (16k cap), M_s11
  scored lower than the base model on a 50-question check (.14 vs .30), mostly because thinking did not finish
  (truncation counted as wrong). Use them with thinking off.
* **Ceiling items do not improve**; the high S5 scores (.73-.79) are in-distribution scores.
* The pre-registered combined criterion was **not met**: reality-control accuracy fell from .932 (base) to .892 (M).
* Whether the gain is a shortcut is not answered: the post-training fingerprint check (exp030) passed no direction gate.
* One base model, one recipe, three seeds; Chinese-language items; no human evaluation.

## Files

Adapter weights are not part of the code repository (the hashes above identify them); a copy per adapter will be
uploaded as `adapters.safetensors` plus `adapter_config.json` (with local paths removed).
