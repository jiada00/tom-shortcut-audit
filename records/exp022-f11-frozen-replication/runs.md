# exp022 runs

格式按 `内部实验记录规范`。无模型调用，花费 0。题集与结果 jsonl/json 在 `_build/gapa/exp022/out/`（不入库，仓外唯一副本，可由种子重生成）。

| 日期时间 | 谁 | 代码提交 | 命令 | 输入 | 被测 | 样本（计划/完成） | 花费 | 输出 | 状态 |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-03 11:37 | gapa · opus | 未提交；当时 run.py 未记哈希（评审 P2 指出），**不等于**冻结版 | `PYTHONHASHSEED=0 uv run --no-project --with scikit-learn python _build/gapa/exp022/run.py --check ../tomaudit/_build/interlock/out/val.jsonl` | exp017 val f5590d55（**旧数据**） | 规则 F11 + REF + F0 | 400 / 399 | 0 | out/result_check_val.json 550037ad（已被第 3 行覆盖） | **管线核对**（冻结前，不是本实验数据）：R-g .965、R-a .363、R-z 1.000、F11 10/10 格，与 exp017 tables.json 一致 |
| 2026-12-03 ~11:40 | gapa · opus | 无（一次性模拟） | `python3 -c …`（20000 次，两边按 exp017 val 七条规则合并 acc 各抽 400/399 对） | exp017 val 七个合并 acc | 判据二容差 ±.08 的误判率 | 20000 / 20000 | 0 | 终端：≥ 6/7 在容差内 .9975；7/7 .92265 | 冻结前定容差用，不涉新数据 |
| 2026-12-03 11:43 | gapa · opus | 未提交，run.py sha256 b16e626f（= 冻结提交里的版本，提交后可核） | 同第 1 行 | exp017 val f5590d55（**旧数据**） | 同第 1 行 + 判据二 | 400 / 399 | 0 | out/result_check_val.json 2e76d77c · .md | **管线核对（修订后代码）**：判据一 10/10、判据二 7/7（差均为 0，自己比自己）、R-z 1.000、M = 6000 口径 10/10；结局行正确显示「核对模式，不是结局」 |
| 2026-12-03 11:44:20 | gapa · opus | **3dd404f**（冻结提交，11:44:17；run.py b16e626f） | `PYTHONHASHSEED=0 uv run --no-project --with scikit-learn python _build/gapa/exp022/run.py --fresh` | 新生成 fresh.jsonl 6570e43d（种子 15,000,000 段，生成时间 11:44:20 晚于冻结提交 3 秒；冻结件哈希断言通过，readme/run.py 无未提交改动） | F11 七条 + REF + F0 | 400 / 400（生成失败 0，作废 0） | 0 | out/result_fresh.json 2984aeb2 · result_fresh.md | **正式运行 · 结局「复现」**：判据一 10/10 格；判据二 7/7（R-e 差 +.079，距容差 .001）；R-z 1.000；M = 6000 口径 10/10 |
