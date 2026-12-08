# exp005 runs

格式：日期时间 · 谁 · 代码提交 · 命令 · 输入 · 模型与参数 · 样本数 · 花费 · 输出 · 状态

- 2026-12-01 08:06 · hard（sonnet）· cdc393f · `uv run --no-project python _build/hard/run.py --config flash --limit 1 --tag _smoke` · `_build/hard/items.jsonl` sha8 94a09dd5 · deepseek-flash，temperature 0 · 1/1 · $0.001 · `_build/hard/raw/flash_smoke.jsonl` · 完成（冒烟，不进判分）
- 2026-12-01 08:06 · hard（sonnet）· cdc393f · `uv run --no-project python _build/hard/run.py --config opus --limit 1 --tag _smoke` · 同上 · claude-opus-5-5，`claude -p` 隔离 · 1/1 · $0.023 · `_build/hard/raw/opus_smoke.jsonl` · 完成（冒烟，不进判分）
- 2026-12-01 08:10–08:50 · hard（sonnet）· ca8abfc · `uv run --no-project python _build/hard/run.py --config flash --workers 6` · items.jsonl sha8 94a09dd5 · deepseek-flash，temperature 0 · 864/864 · $1.52（不含冒烟） · `_build/hard/raw/flash.jsonl` · 完成（重试 1 题，重试后无失败）；flash 12 格无一格缺口 → opus 走「无缺口」分支
- 2026-12-01 08:55–09:05 · hard（sonnet）· ca8abfc · `uv run --no-project python _build/hard/run.py --config opus --only _build/hard/opus_keys.txt --workers 4`（格：h1_L3 h2_L3 h3_L3 h4_L3，264 题）· items.jsonl sha8 94a09dd5 · claude-opus-5-5，`claude -p` 隔离 · 计划 264 / 完成 58 · opus 本轮 $0.75；全实验累计 list $2.29（含两次冒烟）· `_build/hard/raw/opus.jsonl`（58 行）· 中断：maintainer 要求暂停（kill 进程；已写入的保留，续跑自动跳过已完成）
- 2026-12-01 09:10–09:40 · hard（sonnet）· ca8abfc（`BUDGET_STOP` 改 4.6，未提交前版本为 4.0；判据不变）· `uv run --no-project python _build/hard/run.py --config opus --only _build/hard/opus_keys.txt --workers 4`（续跑，跳过已完成 58）· items.jsonl sha8 94a09dd5 · claude-opus-5-5 隔离 · 计划 264 / 累计完成 250 · 全实验累计 list $4.65（含冒烟）· `_build/hard/raw/opus.jsonl` · 完成（预算到 $4.6 线停，余 14 题未跑，按实际成对数报告：h1_L3 27 对、h2_L3 22 对、h3_L3 30、h4_L3 28）
