---
license: apache-2.0
library_name: mlx
base_model: Qwen/Qwen3.5-4B
base_model_relation: adapter
language:
- zh
pipeline_tag: text-generation
tags:
- mlx
- lora
- theory-of-mind
- research-artifact
---

# LoRA adapters of the exp014 training probe (Qwen3.5-4B, trained and used WITHOUT thinking)

Code and data: [https://github.com/jiada00/tom-shortcut-audit](https://github.com/jiada00/tom-shortcut-audit) · Paper: [https://arxiv.org/abs/ARXIV_ID_TBD](https://arxiv.org/abs/ARXIV_ID_TBD) · Author: Jiada Zhao (Independent Researcher; ORCID 0009-0004-3602-3770), paper@zhaojiada.com

These are research artifacts from a pre-registered supervised fine-tuning probe in the paper
*Auditing Higher-Order Theory-of-Mind Items for Shortcuts*. They are **not** a recommended model for any task.

**Format: MLX, not PEFT.** Each sub-folder holds `adapters.safetensors` and `adapter_config.json` in the directory layout of
`mlx-lm 0.32.2` (`mlx_lm.lora`); `adapter_config.json` is trimmed of local paths and adds `selected_iter`. They load with `mlx_lm.load(..., adapter_path=...)` on Apple silicon; they cannot be
loaded by `peft` / `transformers` as they are. Qwen3.5-4B is a vision-language model; these adapters target its text tower and load through `mlx_lm`, not `mlx-vlm`. Eight adapters, one sub-folder each (`M_s11/`, ..., `C0_s12/`).

## Usage (thinking OFF)

The adapters were trained and evaluated with thinking off, so **always render the prompt with `enable_thinking=False`**.
Install `pip install "mlx-lm==0.32.2"` (it brings the `hf` command), then download one adapter folder; the base model is fetched by `load()` below:

```bash
hf download jiusi00/tom-shortcut-audit-lora --include "M_s11/*" --local-dir lora
```

```python
from mlx_lm import load, generate

model, tok = load("Qwen/Qwen3.5-4B", revision="851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a", adapter_path="lora/M_s11")  # drop adapter_path for the plain base model

system = "你是一个认真阅读材料、回答选择题的助手。"
user = ("请阅读下面的材料，回答问题。只输出所选选项的字母（A 或 B），不要输出任何其他文字。\n\n"
        "【材料】\n小王和小李在办公室里。小王把钥匙放进了抽屉。小王离开后，小李把钥匙挪到了书架上。\n\n"
        "【问题】\n小王回来后会去哪里找钥匙？\nA. 书架\nB. 抽屉\n\n你的答案（只写一个字母）：")
prompt = tok.apply_chat_template(
    [{"role": "system", "content": system}, {"role": "user", "content": user}],
    add_generation_prompt=True, tokenize=False, enable_thinking=False)  # thinking OFF
print(generate(model, tok, prompt=prompt, max_tokens=16))
```

The example is an API demonstration, not a capability check: the adapters are research probes trained on a narrow question format, not general improvements.

## Base model

Qwen3.5-4B (instruct), Apache-2.0. Obtained from ModelScope; the downloaded revision was not recorded, but both shards are byte-identical to Hugging Face `Qwen/Qwen3.5-4B` at revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` (checked 2026-12-08),
so the base is identified by weight hashes (sha256):
`model.safetensors-00001-of-00002.safetensors` `26a93f066e1916adb13453dae5a0c707c0fbc71299ed98779571a907b8e74c61`,
`model.safetensors-00002-of-00002.safetensors` `cb544bd9bfae93dc59b0f22b292f5933573854a7f9b97835c67060d7d910e188`.

## Training

LoRA (rank 16, scale 2.0, dropout .05) on the last 16 layers, lr 5e-5, micro-batch 2 x accumulation 4,
5,226 micro-batches (about 1,307 optimiser steps), maximum sequence 1,024 tokens, prompt tokens masked,
`mlx-lm 0.32.2` on one Apple-silicon Mac with 48 GB, `enable_thinking=False` throughout (training prompts end at the non-thinking
generation prompt). Config: `_build/lora/lora_cfg.yaml` in the code repository (the shipped `adapter_config.json` holds the same hyper-parameters). Seeds 11, 12, 13.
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

## Adapters

The checkpoint of each run was chosen on a tuning set by the pre-registered rule (see `PREREGISTRATIONS.md`, exp014, [https://github.com/jiada00/tom-shortcut-audit/blob/main/PREREGISTRATIONS.md](https://github.com/jiada00/tom-shortcut-audit/blob/main/PREREGISTRATIONS.md)); the selection file is not shipped, the selected iterations are listed below.
"selected_iter" counts micro-batches as mlx-lm does (the config's `iters` = 5226 is the total number of micro-batches). Valid seeds: M 3, C1 3, C0 2 (N0 and C2 had no eligible checkpoint;
one C0 seed was excluded by the pre-registered rule). Hashes are in `ADAPTERS.tsv`.

| Adapter | selected_iter | file | bytes | sha256 |
|---|---|---|---|---|
| M_s11 | 4800 | `M_s11/adapters.safetensors` | 64961208 | `01426452294386af1d1c98d12687e6c404f633569affbf3613b1ece759123608` |
| M_s12 | 4800 | `M_s12/adapters.safetensors` | 64961208 | `97191295688aadb69fef955e426d49525276f970153d4187f152ad897bdd2f1e` |
| M_s13 | 5226 | `M_s13/adapters.safetensors` | 64961208 | `017fe70c95ac30186115c4e1b5abfcf0f0267fb217e87bf767f2b242dc03af79` |
| C1_s11 | 5226 | `C1_s11/adapters.safetensors` | 64961208 | `570fdd8a5c13098dab56e8984db922edf5224c6f828f71e701efea62c4801eae` |
| C1_s12 | 4800 | `C1_s12/adapters.safetensors` | 64961208 | `0c615fba52d1ec249a2e6801d4461c155bf1dd943297ad19bd10c89eb4ae6887` |
| C1_s13 | 5226 | `C1_s13/adapters.safetensors` | 64961208 | `286d261b85d5da1ba5e2e43a351e81f8fa1954083bbe8ca0a3a223cfb1590cdc` |
| C0_s11 | 4800 | `C0_s11/adapters.safetensors` | 64961208 | `4137155d1bc87397faff67a87d14f1264bba4ea9b0765ad37eb31ca9fbe62208` |
| C0_s12 | 4800 | `C0_s12/adapters.safetensors` | 64961208 | `5e5daea2f25ed048ffecdc5dc7234bd6a894288988918f6d6f9c6406a2fb17b0` |

Conditions: **M** multi-task belief mix, **C1** 60% belief + 40% control questions, **C0** control questions only (N0 and C2, two further paper conditions, have no adapter here).

## Intended use and limitations (read before using)

Numbers are from the paper (Table 6): S4 = development stage, S5 = sealed stage; "main set" = held-out `mislead` mechanism, seed means.

* **Gains are confined to the generator's item family.** On items from the training distribution M reaches .963 (S4) / .961 (S5) paired accuracy. On the held-out `mislead` main set M reaches .713 (S4) / .768 (S5) against base .055 / .040; on the discrimination set (a robustness gate, base ~.000) .758 / .786.
  On harder, longer "ceiling" questions the M adapters (three seeds) showed **no improvement** in a post hoc check (v7 validation split, sealed set not used): with
  thinking off, 200 questions, paired accuracy base .07 vs M-seed mean .02 (difference -.047, 95% interval -.107 to +.007);
  single-question accuracy .26 vs .23, around the 4-choice chance level .25. C1/C0 were not evaluated on these questions. Full table: [`records/exp014-lora-belief/ceiling-summary.md`](https://github.com/jiada00/tom-shortcut-audit/blob/main/records/exp014-lora-belief/ceiling-summary.md).
* **Training and the main evaluations use thinking off; thinking-on was only a side check.** On a 50-question ceiling subset,
  M_s11 scored .14 (single-question) with thinking on (16k cap, truncation counted as wrong) versus .28 with thinking off, while the base model scored .30 in both modes;
  the thinking-on gap comes mostly from thinking that did not finish. Use the adapters with thinking off.
* **The pre-registered combined criterion was not met.** Reality-control accuracy fell from .932 (base) to .892 (M) at S5 (difference -.041, 95% interval -.050 to -.032; the criterion required a lower bound above -.03 and accuracy of at least .90). The control gate failed for M, C1 and C0.
* **Other pre-registered results were negative or uninformative.** The transfer criterion (M against N0) was not tested because N0 was uninterpretable; the exclusion arm (C0) cannot be judged because C0 failed the control gate; the pre-registered action-prediction comparison M - C1 was reversed (C1 better: -.085, Holm p = .0006, S5).
* Whether the gain is a shortcut is not answered: the post-training fingerprint check (exp030, different-mechanism items) passed no direction gate.
* One base model, one recipe, three seeds; Chinese-language items; no human evaluation.

## Citation

```bibtex
@misc{zhao2026tomshortcutaudit,
  title        = {Auditing Higher-Order Theory-of-Mind Items for Shortcuts: One Rule Solves {ToMBench}'s Second-Order False-Belief Questions},
  author       = {Zhao, Jiada},
  year         = {2026},
  eprint       = {ARXIV_ID_TBD},
  archivePrefix = {arXiv},
  url          = {https://arxiv.org/abs/ARXIV_ID_TBD}
}
```
