# exp010 运行日志

| 日期时间 | 谁 | 代码提交 | 命令 | 输入 | 模型/参数 | 样本数 | 花费 | 输出 | 状态 |
|---|---|---|---|---|---|---|---|---|---|
| 12-01 午 | order · opus | 未入库（流式复现） | 见 `_build/order/trunc/` | exp006 原始输出（主目录 `_build/implicit/raw/` 只读） | claude -p claude-opus-5-5 | 6 复现 | 计入总账（<$0.1，未单列） | `_build/order/trunc/`（12 个文件） | 完成：截字是模型自身输出，非管道问题 |
| 12-01 14:35 | order · flash | 预登记提交前 | `uv run --no-project python _build/order/run.py --config flash --items _build/order/items_smoke.jsonl --plan _build/order/plan_smoke_flash.json --tag _smoke --workers 4` | items_smoke.jsonl（order-10 开发对，种子 910000，26 题） | deepseek-flash t=0 max_tokens 12000 | 26/26 | $0.138 | `_build/order/raw/flash_smoke.jsonl` | 完成，校价冒烟，不计分 |
| 12-01 14:45 | order · opus | 同上 | 同上，`--config opus --plan plan_smoke_opus.json --workers 3` | 同上（main+pc1+rc，6 题） | claude-opus-5-5 隔离 | 6/6 | $0.099 | `_build/order/raw/opus_smoke.jsonl` | 完成，校价冒烟，不计分 |
| 12-01 | order · 子 agent×2 | — | 盲答 x/y 版开发样题各 32 题 | `dev_x.md`/`dev_y.md`（钥匙 `dev_key.json`，不给 agent） | 子 agent（默认模型） | 64/64 | 未单列（计入总账估 ≤$0.5） | 见 readme 九 | 完成，评审 ①（数据前） |
| 12-01 | order · flash | 6614d65 | `uv run --no-project python _build/order/run.py --config flash --items _build/order/items.jsonl --plan _build/order/plan_flash_s1.json --workers 8` | items.jsonl（sha256 538d1b6d） | deepseek-flash t=0 max_tokens 12000 | 60/60 对（600 调用） | $1.59 | `_build/order/raw/flash.jsonl`（累计，末 sha256 见下） | 完成，阶段 1（3–7 阶），7 阶 9/12 = .75 → 触发阶段 2 |
| 12-01 | order · flash | 6614d65 | 同上，`--plan plan_flash_s2.json` | 同上 | 同上 | 36/36 对（360 调用） | $1.31 | 同上 | 完成，阶段 2（8–10 阶） |
| 12-01 | order · flash | 6614d65 | 同上，`--plan plan_flash_dense.json`（`make_plan.py --levels 7 8 --block spare --kinds ladn1`） | 同上 | 同上 | 24/24 对（240 调用） | $0.88 | 同上 | 完成，加密：n*=8，补 7、8 阶备用池 |
| 12-01 | order · opus | 6614d65 | `--config opus --plan plan_opus.json --workers 4` | 同上（main+pc1+rc） | claude-opus-5-5 隔离 | 22/36 对完成、14 组被拒 | $1.64 | `_build/order/raw/opus.jsonl`；日志 `raw/opus_main_first.log` | 部分：并发 4 路各预留上界 $0.9，账面撑到 $8.12，14 组被预算守卫拒开（并非真实不足，已结算仅 $5.65） |
| 12-01 | order · opus | 6614d65 | 同上，`--workers 2`（续跑，已完成组自动跳过） | 同上 | 同上 | 14/14 对 | $1.10 | 同上；日志 `raw/opus_main_resume.log` | 完成：opus 7/8/9 阶各 12 对齐。判据与矩阵未改，仅降并发 |
| 12-01 | order · 子 agent | — | 评审 ②（结论措辞，数据后） | report.md + judge_out.md | 子 agent | 1 | 未单列 | 见 readme 九/十 | 见 DONE |

**原始输出哈希（正式，仓外/不入库的 raw 走 `git add -f` 的小文件除外）**：`_build/order/raw/flash.jsonl` sha256 `00ae0c40fade4cda09c8ebfc492bab8b6501b5b7544b3a5558c85787c1eca91e`（1200 条）；`raw/opus.jsonl` sha256 `12583d90dc51052bc364cb7c6e88769abd7d68bef89b30d0217f8f8f2cd8ca72`（216 条）；`raw/flash_smoke.jsonl` `ec67949232e7f399…`；`raw/opus_smoke.jsonl` `8e02ca5e9af5059b…`；账 `raw/budget.jsonl`（含全部预留/结算）。账面合计已结算 $6.754（含冒烟 $0.237，不含评审子 agent）。
