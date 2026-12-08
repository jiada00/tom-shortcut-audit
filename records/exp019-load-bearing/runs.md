# exp019 runs

格式：日期时间 · 谁 · 代码提交 · 命令 · 输入（题集 + sha256 前 8 位）· 被测 · 样本（计划/完成）· 花费 · 输出 · 状态

试点（pilot / smoke）不是正式集，数字只用于迭代生成器；v1–v5 的试点题集已被后续版本覆盖（仓外无副本），只留结论。

| # | 时间 | 谁 | 提交 | 命令 | 输入 | 被测 | 样本 | 花费 | 输出 | 状态 |
|---|---|---|---|---|---|---|---|---|---|---|
| p1 | 12-02 | loadbear · opus | 未提交（v1） | `gen.py pilot 30` 随机生成器 | — | — | 30/格 计划；k≥3 next 成对 1/500 | 0 | 覆盖 | 作废：随机生成产出率过低，改构造式 |
| p2 | 12-02 | loadbear · opus | 未提交（v1 构造式） | gen/cert/run_rules pilot | pilot（已覆盖） | 规则族 | 30/格 | 0 | 覆盖 | 完成：G-static-before 击穿 6 格；why 门盲双候选 .25；GS-trust-speaker 击穿 why4 |
| p3 | 12-02 | loadbear · opus | 未提交（v2–v3） | 同上 + `lr.py pilot smoke` | pilot、smoke（已覆盖） | 规则族 + LR | 30/格 | 0 | 覆盖 | 完成：固定规则全 ≤ .20；AX .21–.47；L-struct why .42–.80 击穿 |
| p4 | 12-02 | loadbear · opus | 未提交（v4–v5） | 同上 | 同上 | 同上 | 30/格（why4 15–24） | 0 | 覆盖 | 完成：L-struct why 仍击穿（.40–.65） |
| p5 | 12-02 | loadbear · opus | 4b0e338（v6） | `for s in pilot smoke; do gen.py $s 30; cert.py out/$s.jsonl; run_rules.py $s; done; lr.py pilot smoke` | pilot c1ce3087、smoke 5a6d621c | 规则族 + LR | 30/格；why4 18 / 22 | 0 | `_build/loadbear/out/{pilot,smoke}.*` | 完成：固定规则 0 击穿（最高 G-static-before .19）；核证对账 0 不一致；L-struct why2 .57/.60、why3 .53/.47 击穿，next ≤ .20 |
| p6 | 12-02 | loadbear · opus | c75d94b（v7） | 同 p5 | pilot 56104a95、smoke e1d5e35d | 规则族 + LR | 30/格；why4 17 / 17 | 0 | 同 p5（覆盖 v6） | 完成：固定规则 0 击穿；核证 0 不一致；L-struct why2 .43/.53、why3 .30/.50、why4 .47/.12 仍击穿。预登记后、正式集前的生成器修改（判据未动） |
| f0-gen | 12-02 | loadbear · opus | 67011ca（v8） | `gen.py dev 40; gen.py val 40; cert.py out/{dev,val}.jsonl` | — | — | 40 对/格；why4 试 73 种子成 40（dev、val 各失败 33） | 0 | `_build/loadbear/out/dev.jsonl` **e798663a**（仓外唯一副本）、`val.jsonl` **2879a262**；`*.cert.json` | 完成：核证 480/480 对通过，对账不一致 0，丢弃 0 |
| f0-rules | 12-02 | loadbear · opus | 67011ca | `run_rules.py dev; run_rules.py val; depth.py dev; depth.py val` | dev e798663a、val 2879a262 | 规则族 | 40/格 | 0 | `out/{dev,val}.rules.{json,md}`、`out/{dev,val}.depth.{json,md}` | 完成：进闸门非 L 族 0 击穿（最高 G-static why2 .19）；AX-noaccept .24–.45；AX-d1 .75–.98；AX-top2 .57–1.00 |
| f0-lr | 12-02 | loadbear · opus | 67011ca | `lr.py dev val` | 同上 | L 族 | 40/格 | 0 | `out/dev-val.lr.{json,md}` | 完成：**闸门不过**——L-struct（含递归）why3 .47 / .30、why4 .33 击穿；L-struct-noacc 只在 why2（对照格）dev-cv .30 击穿；L-nchar ≤ .05 |
| f1-gen | 12-02 | loadbear · opus | e4625bb（v9，修订轮 1） | `gen.py dev1 40; gen.py val1 40; cert.py out/{dev1,val1}.jsonl` | — | — | 40 对/格；why4 试 60 种子成 40（各失败 20） | 0 | `out/dev1.jsonl` **9ba22e85**、`out/val1.jsonl` **a1dcb06f**（仓外唯一副本）；`*.cert.json` | 完成：核证 480/480 通过，对账不一致 0，丢弃 0 |
| f1-rules | 12-02 | loadbear · opus | e4625bb | `run_rules.py dev1; run_rules.py val1; depth.py dev1; depth.py val1` | dev1 9ba22e85、val1 a1dcb06f | 规则族 | 40/格 | 0 | `out/{dev1,val1}.rules.*`、`out/{dev1,val1}.depth.*` | 完成：k≥3 格非 L 族 0 击穿；val1 对照格 next2：G-static-before、GS-last-acc-before .25 击穿（对照格，不进闸门）；AX-d1 .71–1.00 |
| f1-lr | 12-02 | loadbear · opus | e4625bb | `lr.py dev1 val1` | 同上 | L 族 | 40/格 | 0 | `out/dev1-val1.lr.{json,md}` | 完成：**闸门不过**——L-struct why3 .35/.40、why4 .33/.43 击穿；**L-struct-noacc（不含递归）why4 dev→val .325（p 5e-7）击穿**；修订轮到此为止（见 report） |
| fix-lr | 12-02 | loadbear · opus | 下一提交 | `lr.py dev val; lr.py dev1 val1` 重跑 | 同上 | L 族 | — | 0 | `out/{dev-val,dev1-val1}.lr.json` | 完成：修 lr.py 输出文件名 bug（循环变量 b 覆盖了集合名，JSON 写到 `<dev>-<b值>.lr.json`）；重跑表格与原 md 逐字一致（diff 为空），数字不变 |
| f1-coef | 12-02 | loadbear · opus | 下一提交 | `coef.py`（why 题、特征标准化后全量 LR，打印前 6 大系数） | dev e798663a、dev1 9ba22e85 | L-struct / -noacc 诊断 | 全部 why 对 | 0 | 只打印 | 完成：三拟合前 6 均为 len、sup_timed、n_xsee(−)、is_static_before、is_flat / lastbefore_speaker / is_none；is_actual 与对 X 指认计数不在前 6——修订轮 1 的靶子瞄偏（report §六.2） |
| ph-rerun | 12-02 | loadbear · opus（评审② 子 agent 造规则） | 下一提交 | `cd _build/loadbear/ph; python final.py; python lr_ph.py; python r_union.py` | dev1 9ba22e85、val1 a1dcb06f | 事后族 PH（评审②） | 40/格 | 0 | `out/ph-{final,lr_ph,r_union}.txt` | 完成：与评审报告一致；PH-spk-full（不递归，k 层嵌套 + 静态说话人门）k≥3 四格两集全击穿（next .93–.97，why .38–.59）；N-pairgate（0 层）next3/4 .42–.70；U-noaccept+static_before next3/4 .24–.35 击穿（评审未提）；L-ph-shallow 未击穿，-spk 击穿 next；不改 §七判定 |
| gate-label | 12-02 | loadbear · opus | 下一提交 | `run_rules.py {dev,val,dev1,val1} --md out/<s>.rules.md` | 四集 | — | — | 0 | `out/*.rules.md` | 完成：只改闸门行文字（注明不含 L 族、两表合判，回应评审② 第 6 条）；diff 仅此 1 行，数字不变 |
