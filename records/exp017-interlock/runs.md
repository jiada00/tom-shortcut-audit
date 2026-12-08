# exp017 runs

格式见 内部实验记录规范。无模型调用，花费 0。题集 jsonl 在 `_build/interlock/out/`（不入库，仓外唯一副本），只记 sha256 前 8 位。

| 时间 | 谁 | 代码提交 | 命令 | 输入 | 模型 | 样本 | 花费 | 输出 | 状态 |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-02 | interlock / opus 5.5 | b41eba9 + 未提交 core/tpl/gen 草稿 | `python3 gen.py --split smoke --per 10 --out out/smoke.jsonl`（种子 8,900,000+） | 无 | 无 | 100/100 对 | 0 | out/smoke.jsonl 1d3ab3e8 | **冒烟**（只看结构：接受率 100%、A/B 的 k_min 全 = n；未跑任何规则 / 门）。之后改了生成器（选项改为文中全部地名、字面层诱饵换值），作废此文件 |
| 2026-12-02 | 同上 | 同上（改后） | 同上，`--out out/smoke2.jsonl` | 无 | 无 | 100/100 | 0 | out/smoke2.jsonl 9fcce34d | **冒烟**：100/100 过 I1–I5，k_min 全 = n；选项数 6–11（8–10 占 96%）；未跑规则 / 门。发现单人「私下商量」句不通，改模板 |
| 2026-12-02 | 同上 | 未提交 v1 + rules/run_all 草稿 | 评审①子代理在 smoke2 上跑 c.py / b.py（仓外 <tmp>） | smoke2 9fcce34d | 无 | 100 对 | 0 | 评审①意见 | **评审**：c.py top-2 覆盖 1.00，b.py 成对 .72 → 生成器 v1 作废，改 v2（见 readme 修订记录） |
| 2026-12-02 | 同上 | 未提交 v2 草稿 | `python3 gen.py --split smoke --per 10 --out out/smoke3.jsonl`；`python3 textcheck.py out/smoke3.jsonl`；`run_all.py --smoke out/smoke3.jsonl` | 无 | 无 | 100/100 对（D 52 / P 48） | 0 | out/smoke3.jsonl e4adcfc4；tables_smoke.md | **冒烟**（生成器调试，不算正式数）：认证 100/100；k_min 全 = n；c.py top-2 .46、b.py 成对 12/100；N=10 下 S6-3 F10 4/10 判击穿 1 处；F4 产出率 0（无引用外壳）。只用于检查管线，不据此改判据 |
| 2026-12-02 | 同上 | 1885232（预登记） | `uv run --with scikit-learn python _build/interlock/run_all.py --pilot` | 无 | 无 | 试跑 100/100 对（种子 8,000,000+） | 0 | out/pilot.jsonl 8cf58205；tables_pilot.md | **试跑**：认证 100/100，k_min 全 = n；N=10 下 0 处击穿（最高 F10 S6-3 4/10）；不改生成器、不改判据 |
| 2026-12-02 | 同上 | 1885232 | `uv run --with scikit-learn python _build/interlock/run_all.py`（约 2 分 18 秒） | 无 | 无 | dev 400 对（生成失败 2：S5-4 ×2）/ val 400 对（生成失败 1：S3-4），认证作废 0 → 398 / 399 | 0 | out/dev.jsonl f334e68c、out/val.jsonl f5590d55；tables.md、out/tables.json | **正式**：I1–I6 全过、k_min 全 = n；R1 字面 AUC .464 / .454；击穿 8 处（4 格：S2-3、S5-3、S6-3、S6-4；F10 ×5、F9 ×2、F8 ×1）→ 部分成功 |
| 2026-12-02 | 同上 | 未提交（run_all 接入 F11） | 评审②子代理写 `[internal task record, unpublished]`；主脚本加 F11 后重跑 `run_all.py`（约 55 秒，题集已存在） | dev f334e68c、val f5590d55（未变） | 无 | 398 / 399 对 | 0 | tables.md、out/tables.json（覆盖上一行） | **事后对抗**（修订 R3，看过正式数据后）：击穿 126 处（F11 118 处，10 格全破；R-g .962/.965，R-a .427/.363）→ 结局改为**失败**；上一行的「部分成功」只代表预登记族口径 |
| 2026-12-02 | 同上 | rebase 到 main 82e094e 后 | 复跑 `run_all.py` 验收 | dev f334e68c、val f5590d55 | 无 | 398 / 399 对 | 0 | tables.md | **复算核对**：击穿仍 126 处，所有成对准确率不变；只有 F3 有效选项率（附报项）随哈希种子漂移（原表 .515 / .502，种子固定后 .566 / .584），原因是只读手写规则里有 set 迭代受哈希种子影响 → run_all 固定 `PYTHONHASHSEED=0`，连跑两次 tables.md / tables.json 逐字节一致（tables.md 4e147104） |
