"""exp021 · 恢复混淆矩阵（report 用）。读 set/recover.json 的 conf，ε=.25、ρ=1：
每格一张表：行 = 真实策略，列 = 判对 / 判成真推理 / 判成别的捷径 / 混用 / 无法解释；
另算「判成 X 时真为 X」（均匀先验，readme §六）。用法：python confmat.py [set] → set/confmat.md"""
import json
import sys
from collections import defaultdict
from pathlib import Path

d = Path(__file__).resolve().parent / (sys.argv[1] if len(sys.argv) > 1 else "set")
R = json.load(open(d / "recover.json"))
L = ["# 恢复混淆矩阵（ε = .25，ρ = 1，每条策略 200 个假答题者）", ""]
for key, c in R.items():
    L += [f"## {key}（{c['n_items']} 题）", "", "| 真实策略 | 判对 | →真推理 | →别的捷径 | →混用 | →无法解释 | 判成它时真为它 |", "|---|---|---|---|---|---|---|"]
    got = defaultdict(lambda: defaultdict(int))   # 判出标签 → 真实策略 → 次数
    rows = []
    for s in c["strategies"]:
        cnt = c["conf"].get(f"{s}@0.25", {})
        n = sum(cnt.values()) or 1
        b = defaultdict(int)
        for lab, k in cnt.items():
            got[lab][s] += k
            if lab == s:
                b["ok"] += k
            elif lab == "TRUE":
                b["true"] += k
            elif lab.startswith("混用"):
                b["mix"] += k
            elif lab.startswith("无法解释"):
                b["na"] += k
            else:
                b["other"] += k
        rows.append((s, n, b))
    for s, n, b in rows:
        tot = sum(got[s].values())
        prec = f"{got[s][s] / tot:.2f}" if tot else "—"
        L.append(f"| {s} | {b['ok']/n:.2f} | {b['true']/n:.2f}" if s != "TRUE" else f"| {s} | {b['ok']/n:.2f} | —")
        L[-1] += f" | {b['other']/n:.2f} | {b['mix']/n:.2f} | {b['na']/n:.2f} | {prec} |"
    L.append("")
(d / "confmat.md").write_text("\n".join(L))
print(d / "confmat.md")
