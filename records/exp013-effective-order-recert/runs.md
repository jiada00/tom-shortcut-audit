# exp013 runs

输入哈希（sha256 前 8 位）：`_build/order/items.jsonl` 538d1b6d · `_build/hard/items.jsonl` 94a09dd5 · `_build/trueorder/val/samples.json` bacebaa7。均无模型调用，花费 $0。

| 日期时间 | 谁 | 代码提交 | 命令 | 输入 | 被测模型 | 样本数 | 花费 | 输出 | 状态 |
|---|---|---|---|---|---|---|---|---|---|
| 12-02 | recert(sonnet) | 预登记前（工作区） | `python _build/recert/certify.py --selftest` | 三题集（核对金标，不统计 r） | 无 | 7 手算 + 编码核对 order384/trueorder32/hard180 | $0 | stdout | 完成（评审 ① 前后各一次，均 OK） |
| 12-02 | recert(sonnet) | acf67ac（预登记提交，早于下行） | `python _build/recert/run_recert.py` | 同上 | 无（含 flash/opus 已有答案做事后描述） | exp010 192 对、exp011val 16 对、exp005h1 90 对 | $0 | `_build/recert/out/{results.md,results.json,pairs.json}`（results.json sha256 前 8 位 b3f19998） | 完成 |
| 12-02 | recert(sonnet) | 同上之后 | `python _build/recert/explore_xonly.py`（评审②后补算未满阶列，重跑一次）| exp010 | 无 | 192 题 x 版 | $0 | `_build/recert/out/explore_xonly.txt` | 完成；**预登记外的事后探索**，不进判定 |
