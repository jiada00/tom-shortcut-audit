# tom-shortcut-audit

Code, generated item sets, pre-registration records and experiment records for the paper

> **Auditing Higher-Order Theory-of-Mind Items for Shortcuts: One Rule Solves ToMBench's Second-Order False-Belief Questions**
> Jiada Zhao (Independent Researcher; ORCID [0009-0004-3602-3770](https://orcid.org/0009-0004-3602-3770)) · paper@zhaojiada.com · repository: `https://github.com/jiada00/tom-shortcut-audit` · paper link: `https://arxiv.org/abs/ARXIV_ID_TBD` · DOI: `DOI_TBD`

This is a whitelisted export of the files the paper needs, with local paths turned into parameters.
It is **not** the development repository: its commit history, private notes and sealed material are not included.

## What is here

| Path | Content |
|---|---|
| `engine/` | item engine (`slab_engine`; the prefix is a historical code name, kept so that imports and records stay valid) with its tests and `uv.lock` |
| `_build/<name>/` | per-experiment generators, attacking rules, judges and analysis scripts (kept at the original relative paths, so paths in `records/` still resolve) |
| `data/` | non-sealed generated item sets (gzip) + `MANIFEST.tsv` (sha256 of every payload file; the licence file and the manifest itself are not listed); `data/LICENSE` is CC BY 4.0 |
| `records/` | experiment reports, run logs and rule-verdict tables for exp005–exp030 (`INDEX.tsv` has sha256) |
| `PREREGISTRATIONS.md` | the criteria sections written before the data, verbatim, with original-repository commit hash, author date and sha256 |
| `hf/` | model card and adapter hashes for the LoRA probe (the weights are distributed separately on Hugging Face, `jiusi00/tom-shortcut-audit-lora`) |
| `THIRD_PARTY.md` | third-party benchmarks and models: licence, source, what we ship |
| `scan.md` | the sanitisation scan report for this export (0 unresolved hits) |
| `WHITELIST.tsv`, `GENERATED.txt` | every exported file and why (copied files / generated files) |

## Reproduce — one command, no big model (recomputes Table 6b only)

```bash
bash scripts/smoke.sh      # needs: python3, uv; about 1 minute; no GPU, no API key
```

It restores `data/` (and checks every sha256), recomputes the 36 verdicts of the post-training fingerprint
analysis (exp030, paper Table 6b) from the model answers we ship, and compares them cell by cell with
`records/exp030-posttrain-fingerprint/report.md`. Expected last line: `共 9 格 × 4 个比较，不一致 0 个`.

Environment: `engine/uv.lock` pins the engine. The smoke test needs only numpy. Other analysis scripts additionally
use scikit-learn, scipy, pandas, statsmodels and matplotlib; scripts that run models use `transformers` or `mlx-lm`
(each script's header gives its `uv run --with …` line; there is no single requirements file for all of them). Paths are controlled by two variables:
`TOMAUDIT_ROOT` (repo root, default: current directory) and `TOMAUDIT_CACHE` (large files; default `~/.cache/tomaudit`;
`smoke.sh` sets it to `./cache`). Scripts that call a language model read `TOMAUDIT_LLM_BASE_URL` and
`TOMAUDIT_LLM_API_KEY` (an OpenAI-compatible endpoint); the DeepSeek review helpers read `DEEPSEEK_API_KEY`.

## What needs more than the smoke test (honest hardware note)

* Everything that **runs a model** (exp005, 010, 011, 013, 014, 021, 022, 030 and the ceiling checks) was run on
  one Apple M5 machine with 48 GB memory, locally with MLX (`mlx-lm 0.32.2`), models Qwen3-8B, Qwen3.5-4B/9B and
  their base versions. Re-running them needs comparable hardware and hours to days per experiment; we did not
  test other platforms. The command of each run is recorded in the `runs.md` of that experiment under `records/`; internal script paths that are not published were replaced by placeholders, so a few recorded commands are not runnable as written.
* The audits of **third-party benchmarks** (exp016, exp018) need the benchmark files, which we do not redistribute
  (see `THIRD_PARTY.md`); we ship scripts, item identifiers and the verdict tables.
* The **sealed question set** of the training probe and of exp023 is not in this repository (hashes only).
* Item generation from seeds is deterministic and model-free; the generators in `_build/*/gen*.py` and `engine/`
  are meant to regenerate the shipped item sets, and `data/MANIFEST.tsv` lets you check the result byte for byte.
  Only the smoke path above was re-run end to end for this export; the other generators were not re-run here.
* Some experiment directories refer to sibling directories that are not shipped (for example `_build/0a-v4`, a
  read-only link to the sealed-set source); those code paths cannot run from this export.
* Scripts such as `analyze.py` and `judge.py` write their outputs next to the inputs; run them in a clean checkout
  copy if you want to keep the shipped files untouched.
* Some wrapper scripts (`*.sh`) once queued heavy jobs behind a local lock; the export removed that wrapper, so
  the commands run the job directly.

## Where each paper number comes from

"Records" = files under `records/<experiment>/`. "Model needed" = re-deriving the number needs a local model run
(the shipped records hold the outputs); "no" = no model run is needed, but this does **not** mean the number is re-derived by the shipped smoke test: only Table 6b is (and Table 3 from its shipped inputs). Other "no" rows may still need external benchmark files (not shipped, see `THIRD_PARTY.md`) or were not re-run for this export.

| Paper number | Script (under `_build/`) | Output / record | Model needed |
|---|---|---|---|
| Table 1, 1b, 1c (five generator designs) | `hard/judge.py`, `order/judge.py`, `trueorder/judge.py` + `report_holdout.py`, `narrgen*/gates*.py`, `interlock/run_all.py` | `records/exp005-*/` … `records/exp017-*/` (`report.md`, `runs.md`); criteria in `PREREGISTRATIONS.md` | exp005/010/011: yes; exp015/017 rule-and-gate parts: no (not re-run for this export) |
| Table 2 / 2a, §5.2 ToMBench second-order collapse | `humaudit/audit.py`, `humaudit/collapse.py`, `pubaudit/judge.py` | `records/exp018-*/judge_out_{dev,val}_{en,zh}.md`, `collapse_out.md` | no (needs the benchmark files, see `THIRD_PARTY.md`) |
| Table 2, Hi-ToM / ExploreToM rows | `pubaudit/judge.py`, `pubaudit/rules.py`, `gapa/a5/hitom_xcell*.py` | `records/exp016-*/judge_out*.md`; `gapa/a8/out/resplit.json` (20-seed re-split) | no (needs the benchmark files) |
| §5.3 interlock / load-bearing / level-k (exp017, 019, 020) | `interlock/`, `loadbear/`, `levelk/` (`run_all.py`, `run_rules.py`, `rules.py`) | `records/exp017-*/`, `records/exp019-*/`, `records/exp020-*/` (`report.md`); `loadbear/out/*.json` | rule parts: no (not re-run for this export) |
| Table 3 (detection floors) | `apow/apow_sim.py`, `apow/apow_report.py` (reads `exp030` primary results) | `records/exp021-*/report.md`; inputs `scale.json`, `seeds.json`, `spec.json` (simulation results) and `exp030/res/primary.json` are shipped under `data/` and restored by `scripts/unpack_data.py` into `cache/apow/` and `cache/exp030/res/`; with `TOMAUDIT_CACHE=$PWD/cache`, `apow_report.py` writes `tables.md` (we checked: identical to our original `tables.md`). The simulator `apow_sim.py` that produced the three simulation files was **not** re-run for this export | tables: no; simulation: not re-run |
| Table 4 (60 verdicts, §5.5), Table 5 / Figure 5 | `fprint/run_model.py` → `fprint/analyze.py`, `classify.py`, `report_tables.py`, `recover.py`; Table 5 / Fig. 5: `gapa/a5/a5_stats.py` | `records/exp021-*/report.md`; `gapa/a4/out/a5_stats_g4.out`; shipped answers `cache/fprint/out/*_logit.jsonl` | answers shipped: **no** for re-classification, yes for re-generating answers |
| Table 6 (LoRA probe, S4 / S5) | `lora/judge.py`, `lora/stats.py`, `lora/shortcut_report.py`, `lora/build_sets.py` | `records/exp014-*/report.md`, `runs.md`, `power-s1.txt`; sealed set: hashes only | needs a GPU/Apple-silicon machine and the base models; sealed set: hashes only |
| Table 6b (post-training fingerprint) | `exp030/analyze030.py`, `exp030/q2_groups.py` | `records/exp030-*/report.md`; **`bash scripts/smoke.sh`** | **no** |
| Table 7 (exp023 audit) | sixth item generator in `engine/` (commands in the run log) | `records/exp023-*/runs.md`; item sets `_build/exp023/` (development and validation only) | cannot be rerun from this package (sealed inputs absent); records are published |
| Table 4.1, Appendix S1–S2 | `fprint/select_set.py`, `fprint/gate.py` | `PREREGISTRATIONS.md` (exp021), `data/` (`fprint/set/*`) | no |
| Figures 1–5 | `paper10/fig1.py … fig5.py`; `paper10/numcheck.py` | `figs/fig1.pdf … fig5.pdf` (under `docs/research/024_arxiv/figs/`; final PDFs shipped) | no (read shipped records; helper modules `paper1/tab1_designs.py`, `paper1/a5ns.py` and `gapa/a3/out/a3.json` are included, the figure scripts were not re-run here) |
| Ceiling checks (limitations) | `lora/ceiling4b*.py` (see `records/exp014-*/runs.md`) | `records/exp014-*/` | yes |

If a number in the paper does not match a script output, the paper's text is the thing to question: please open an issue.

## How the records were produced (workflow note)

The experiments were run by one maintainer working with AI coding agents. In `records/*/runs.md` the executor column
names the agent or model that ran a step; "coordinating agent" is the agent that dispatched and reviewed those steps,
"maintainer" is the human who made the decisions. References to internal task files, notes and specifications of
the development repository (shown as "[internal task record, unpublished]" and similar) point to material that is not published; where an
experiment's criteria lived in such a file, the criteria text itself is reproduced in `PREREGISTRATIONS.md`.
Seeds of the sealed question sets are deliberately not published.

## Pre-registration

`PREREGISTRATIONS.md` lists, per experiment, the criteria sections as they stood before the data, the original
commit hash and author date, and two sha256 values (original text; sanitised text). The history of the
development repository is not part of this export, so the hashes cannot be checked with `git show` here. A time stamp
of the whole record is given in the file; whether a filtered history is published is the author's decision. Honest limit: the time order of criteria and data rests on commit metadata of the private development history; this export ships no independently verifiable time stamp, so read the file as "criteria assembled from the private development record".

## Licences

Scope, so there is no ambiguity: **code** (`engine/`, `scripts/`, `_build/**/*.py|*.sh`, `hf/` templates) is
Apache-2.0 (`LICENSE`). **Everything that is data or documentation** — `data/`, `records/`, `PREREGISTRATIONS.md`,
result files under `_build/*/out/`, `_build/evalpack/ids/`, `docs/` — is CC BY 4.0 (`data/LICENSE`). The paper
and its figures: CC BY 4.0. Each of `data/`, `records/` and `docs/` carries its own `LICENSE` file (CC BY 4.0); result files under `_build/*/out/` and `_build/evalpack/ids/` are CC BY 4.0 as well. Third-party material keeps its own terms (`THIRD_PARTY.md`); the third-party rows with a non-commercial licence mean that our derived verdict tables and identifiers are shared by us under CC BY 4.0 only for what we authored, and nothing here relicenses the original items.
Copyright (c) 2026 Jiada Zhao.

## Citation

Until the paper has an identifier, cite the repository (see `CITATION.cff`; GitHub's "Cite this repository" reads it):

```bibtex
@misc{zhao2026tomshortcutaudit,
  author = {Jiada Zhao},
  title  = {Auditing Higher-Order Theory-of-Mind Items for Shortcuts: One Rule Solves {ToMBench}'s Second-Order False-Belief Questions},
  year   = {2026},
  note   = {Code and records. ORCID 0009-0004-3602-3770},
  url    = {https://github.com/jiada00/tom-shortcut-audit}
}
```
