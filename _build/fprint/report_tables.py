"""exp021 · 从 results.json 生成 report 用的汇总表（→ stdout，markdown）。
表 1：判定矩阵（行 = 格，列 = 模型条件；单元 = 判定 / 众数占比）
表 2：自助四类比例（真推理 / 捷径 / 混用 / 无法解释）按模型条件 × 题型汇总（格内自助分布取均值）
表 3：格式错误率 模型条件 × 格
表 4：Q3 无法解释占比（判定层面）"""
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.load(open(HERE / "results.json"))
rows = R if isinstance(R, list) else list(R.values())
conds = sorted({r["cond"] for r in rows}, key=lambda c: (c.endswith("_think"), "base" in c, c))
keys = sorted({r["key"] for r in rows})
by = {(r["cond"], r["key"]): r for r in rows}
short = lambda c: c.replace("_logit", "").replace("_think", "·思考")
def lab(v):
    return v.replace("无法解释·", "无·").replace("混用:", "混:")
print("### 表 1 判定（众数占比）\n")
print("| 格 | " + " | ".join(short(c) for c in conds) + " |")
print("|---|" + "---|" * len(conds))
for k in keys:
    cells = []
    for c in conds:
        r = by.get((c, k))
        if not r:
            cells.append("")
        elif r.get("cat") == "未完成":
            cells.append(r["verdict"])
        else:
            st = r["stab"]
            mark = "" if st["share"] >= .8 else "（不稳）"
            cells.append(f"{lab(r['verdict'])} {st['share']:.2f}{mark}")
    print(f"| {k} | " + " | ".join(cells) + " |")
CATS = ("真推理", "捷径", "混用", "无法解释")
print("\n### 表 2 自助四类比例（格内自助分布，按题型平均；[min–max] 为格间范围）\n")
print("| 模型条件 | 题型 | " + " | ".join(CATS) + " |")
print("|---|---|" + "---|" * 4)
for c in conds:
    g = defaultdict(list)
    for k in keys:
        r = by.get((c, k))
        if r and r.get("cat") != "未完成":
            g[k.split(":")[0] + (":" + k.split(":")[1].rstrip("0123456789") if k.startswith("lb") else "")].append(r["stab"]["dist"])
    for t, ds in sorted(g.items()):
        f = lambda x: f"{sum(d.get(x, 0) for d in ds) / len(ds):.2f} [{min(d.get(x, 0) for d in ds):.2f}–{max(d.get(x, 0) for d in ds):.2f}]"
        print(f"| {short(c)} | {t} | " + " | ".join(f(x) for x in CATS) + " |")
print("\n### 表 3 格式错误率（按呈现）/ 正确率\n")
print("| 格 | " + " | ".join(short(c) for c in conds) + " |")
print("|---|" + "---|" * len(conds))
for k in keys:
    print(f"| {k} | " + " | ".join(f"{by[(c, k)]['fmt']:.2f} / {by[(c, k)]['acc']:.2f}" if (c, k) in by else "" for c in conds) + " |")
print("\n### 表 4 判定层面四类计数（每条件 12 格）\n")
print("| 模型条件 | 真推理 | 捷径 | 混用（含 TRUE） | 无法解释·不拟合 | 无法解释·格式/不可分 | 未完成 |")
print("|---|---|---|---|---|---|---|")
for c in conds:
    n = defaultdict(int)
    for k in keys:
        r = by.get((c, k))
        if not r:
            continue
        v = r["verdict"]
        if r.get("cat") == "未完成":
            n["未"] += 1
        elif v == "TRUE":
            n["真"] += 1
        elif v.startswith("混用"):
            n["混"] += 1
            n["混真"] += "TRUE" in v
        elif v == "无法解释·不拟合":
            n["不拟合"] += 1
        elif v.startswith("无法解释"):
            n["不可判"] += 1
        else:
            n["捷"] += 1
    print(f"| {short(c)} | {n['真']} | {n['捷']} | {n['混']}（{n['混真']}） | {n['不拟合']} | {n['不可判']} | {n['未']} |")
