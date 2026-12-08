# exp030 runs

每次运行一行。命令均为 `bash _build/exp030/run_one.sh <条件> <outdir>`（mlx-lm 0.32.2，logit 读出），代码提交 b5875d6。

## 冒烟（输出在 `$TOMAUDIT_CACHE/exp030_smoke/`，不进正式分析）

| 日期 | 条件 | 检查点（sha256 适配器） | 行数 | 有效输出率 | 输出 sha256 | 备注 |
|---|---|---|---|---|---|---|
| 2026-12-08 | B0 | 无适配器 | 1620 | 1.000 | 524e7e06f922181becbaa07058c5aaa877bdd6520c77cea3b6e6c60cbd648185 | 与 exp021 q35-4b 逐呈现一致 1.000 |
| 2026-12-08 | M_s11 | step 4800 · 01426452…3608 | 1620 | 1.000 | 1c787de634d9512cc614831d0c51175c04a63ef991e0aa82e0815d2336306ca6 | lb:why 正确率 .126 |
| 2026-12-08 | C1_s11 | step 5226 · 570fdd8a…1eae | 1620 | 1.000 | a52168bbc71f91493365e0f0aedcfb4da21c23ef382b4fedd1a8f320bc52dd12 | lb:why 正确率 .085 |
| 2026-12-08 | C0_s11 | step 4800 · 4137155d…2208 | 1620 | 1.000 | fe2181798eaf96d3e03946952bdff3339f420667694af9e8ed7f3d5d86c05251 | lb:why 正确率 .146 |

## 正式运行（`$TOMAUDIT_CACHE/exp030/out/`）

| 日期 | 条件 | 检查点 | 行数 | 有效输出率 | 输出 sha256 |
|---|---|---|---|---|---|
| 2026-12-08 | B0 | 无适配器 | 1620 | 1.000 | 7a990a6c2df4164d34b9ddf4d2d538fed6efceec31bcf7caebfceaeb3a193979 |
| 2026-12-08 | M_s11 | step 4800 | 1620 | 1.000 | 422cf59089dee2f988befcd52aa6a4a5b103608b85091968bc99e9abb5a0a473 |
| 2026-12-08 | M_s12 | step 4800 | 1620 | 1.000 | c10f9fb820b5d8632112b6706fce0883d88be7020a9ce74be44398a37ac584a3 |
| 2026-12-08 | M_s13 | step 5226 | 1620 | 1.000 | 56880ad442b40e0beedbe9e986da49d9d40c26b3e1d332dd02b8717ffd7bd0db |
| 2026-12-08 | C1_s11 | step 5226 | 1620 | 1.000 | 85701102ca2e7ec20c3c98629a0b06f1533a4214131fa5c8e207261cb9f76206 |
| 2026-12-08 | C1_s12 | step 4800 | 1620 | 1.000 | e4921567c9262cb8674a610669e304e7c5349c764c0d20021ebf297e3e258e58 |
| 2026-12-08 | C1_s13 | step 5226 | 1620 | 1.000 | 87ad6524dbfcda2e9580814b04561039d91fe155d7043ff7c5976b848f83a0ff |
| 2026-12-08 | C0_s11 | step 4800 | 1620 | 1.000 | a48d2772e5e0b5f0d00f916592b0d3dec5b2bd184d004929d5f3ddaa3c3abfaa |
| 2026-12-08 | C0_s12 | step 4800 | 1620 | 1.000 | 087bfedb019e2b57e6ff4668e5c6809eb36e1ef701de653737762b4fcaf408e0 |

冻结提交 5299ad6（代码 b5875d6）之后跑；命令 `bash _build/exp030/queue_formal.sh`（每条件 `bash _build/exp030/run_one.sh <条件> $TOMAUDIT_CACHE/exp030/out`）。

## 分析

| 命令 | 输出 | 备注 |
|---|---|---|
| `uv run --with numpy python _build/exp030/analyze030.py --out $TOMAUDIT_CACHE/exp030/out --res $TOMAUDIT_CACHE/exp030/res --what all` | res/{primary,floor,gates}.json、primary.md | 24 s；依赖 sha 断言通过 |
| `... python _build/exp030/q2_groups.py --res $TOMAUDIT_CACHE/exp030/res --conds M,C1,C0` | res/q2.json | |

未跑：N0、C2、C0_s13（任务单明示不跑）；exp021 分类器标签（次终点）。
