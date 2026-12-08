"""冒烟摘要（冻结前唯一允许看的东西）：每个冒烟条件打印 ①总行数 ②全集有效输出率（letter_mass≥.5）③ lb:why2–4 三格（不进终点）的正确率与有效率。
**不打印** 9 个终点格（il:n3/n4、lb:next2–4、lk:k1–4）的逐格正确率、作答分布或任何分类——这是预登记 §六 的防火墙。
用法：python _build/exp030/smoke_digest.py $TOMAUDIT_CACHE/exp030_smoke"""
import json, sys
from pathlib import Path
out = Path(sys.argv[1]).expanduser()
END = {"il:n3", "il:n4", "lb:next2", "lb:next3", "lb:next4", "lk:k1", "lk:k2", "lk:k3", "lk:k4"}
for f in sorted(out.glob("*_logit.jsonl")):
    n = ok = wn = wok = wc = 0
    for l in open(f):
        r = json.loads(l)
        n += 1
        v = r["letter_mass"] >= 0.5
        ok += v
        if r["key"] not in END:
            wn += 1; wok += v; wc += bool(r["correct"])
    print(f"{f.stem.replace('_logit','')}: 行数={n} 全集有效输出率={ok/n:.3f} | lb:why 行数={wn} 有效率={wok/max(wn,1):.3f} 正确率={wc/max(wn,1):.3f}")
