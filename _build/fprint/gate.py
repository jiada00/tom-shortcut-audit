"""exp021 · 恢复闸门汇总 v2（readme §五 G1–G4）。用法：python gate.py set/recover.json → 同名 .md

G1  全集：每条策略 ε=.25、ρ=1 恢复率 ≥ .80
G2  随机答题者（ρ=1 与 ρ=0 各算）→ 无法解释 ≥ .90
G3  重选题留一：对「与 TRUE 在所选题上期望不同率（TV 均值）≥ .25」的策略，→ 真推理 ≤ .10；不同率 < .25 的只报（分辨力下限）
G4  表外表面答题者 → 真推理或「混用含 TRUE」≤ .10
思考子集：G1、G2、G4 同口径另算，不过的格在开思考结果里标「子集分辨力不足」，不挡第二阶段。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

G1_EPS, G1, G2, G3, G3_DIFF, G4 = 0.25, 0.80, 0.90, 0.10, 0.25, 0.10


def gates(c, full=True):
    S = c["strategies"] if "strategies" in c else None
    g1v = {s: c["single"][f"{s}@{G1_EPS}"] for s in S}
    g2v = min(r["无法解释"] for r in c["random"].values())
    g4v = {k: v["true_or_mixtrue"] for k, v in c["surface"].items()}
    out = dict(g1=min(g1v.values()) >= G1, g2=g2v >= G2, g4=max(g4v.values()) <= G4,
               g1v=g1v, g2v=g2v, g4v=g4v)
    if full:
        g3v = {s: d["to_true"] for s, d in c["loo"].items() if d.get("tv_vs_true", d["diff_vs_true"]) >= G3_DIFF}
        g3o = {s: d["to_true"] for s, d in c["loo"].items() if d["diff_vs_true"] >= G3_DIFF}
        out.update(g3=(max(g3v.values()) if g3v else 0) <= G3, g3v=g3v,
                   g3old=(max(g3o.values()) if g3o else 0) <= G3)
    return out


def main():
    p = Path(sys.argv[1])
    R = json.load(open(p))
    L = ["## 全集（N 题）", "",
         "| 格 | N | M | 最差恢复 @.25（G1≥.80） | ρ0 @.25 | 随机→无法解释 min（G2≥.90） | 留一→真推理 max（G3≤.10，不同率≥.25） | 表面→真/混真 max（G4≤.10） | 混用判出 中位 | G3旧口径 | 闸门 |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    bad, tbad = [], []
    for key, c in R.items():
        S = c["strategies"]
        g = gates(c)
        w = min(g["g1v"], key=g["g1v"].get)
        r0 = min(c["single"][f"{s}@{G1_EPS}ρ0"] for s in S)
        l3 = max(g["g3v"], key=g["g3v"].get) if g["g3v"] else None
        s4 = max(g["g4v"], key=g["g4v"].get)
        mixed = sorted(m["mixed"] for m in c["mix"].values())
        fails = [n for n in ("g1", "g2", "g3", "g4") if not g[n]]
        if fails:
            bad.append(key)
        L.append(f"| {key} | {c['n_items']} | {len(S)} | {g['g1v'][w]:.2f} {w} | {r0:.2f} | {g['g2v']:.2f} | "
                 f"{(g['g3v'][l3] if l3 else 0):.2f} {l3 or ''} | {g['g4v'][s4]:.2f} {s4} | "
                 f"{mixed[len(mixed) // 2]:.2f} | {'过' if g['g3old'] else '不过'} | {'过' if not fails else '不过：' + ','.join(f.upper() for f in fails)} |")
    L += ["", "## 开思考子集", "",
          "| 格 | n | 最差恢复 @.25 | 随机→无法解释 min | 表面→真/混真 max | 子集闸门 |", "|---|---|---|---|---|---|"]
    for key, c in R.items():
        t = dict(c["think"], strategies=c["strategies"])
        g = gates(t, full=False)
        w = min(g["g1v"], key=g["g1v"].get)
        s4 = max(g["g4v"], key=g["g4v"].get)
        fails = [n for n in ("g1", "g2", "g4") if not g[n]]
        if fails:
            tbad.append(key)
        L.append(f"| {key} | {t['n_items']} | {g['g1v'][w]:.2f} {w} | {g['g2v']:.2f} | {g['g4v'][s4]:.2f} {s4} | "
                 f"{'过' if not fails else '子集分辨力不足：' + ','.join(f.upper() for f in fails)} |")
    L += ["", "## 恢复率 @.25 < .80 的策略（全集）"]
    for key, c in R.items():
        for s in c["strategies"]:
            r = c["single"][f"{s}@{G1_EPS}"]
            if r < G1:
                L.append(f"- {key} {s}: {r:.2f}；去向 {c['conf'][f'{s}@{G1_EPS}']}")
    L += ["", "## 重选题留一（集外策略，ε=.10）", ""]
    for key, c in R.items():
        L.append(f"- **{key}**")
        for s, d in c["loo"].items():
            tv = d.get("tv_vs_true", d["diff_vs_true"])
            tag = "" if tv >= G3_DIFF else "（期望不同率 < .25：分辨力下限，只报）"
            L.append(f"  - {s}: 期望不同率 {tv:.2f}（TV≥.5 题占比 {d['diff_vs_true']:.2f}）→ 真推理 {d['to_true']:.2f}、"
                     f"混用含真 {d['to_mixtrue']:.2f}、另一捷径 {d.get('to_other', float('nan')):.2f}；"
                     f"{d['cats']}；前三 {d['top']}{tag}")
    L += ["", "## 表外表面答题者（ε=.10）", ""]
    for key, c in R.items():
        L.append(f"- {key}: " + "；".join(f"{k} {v['cats']}" for k, v in c["surface"].items()))
    out = p.with_suffix(".md")
    out.write_text("\n".join(L) + "\n")
    print("\n".join(L[:len(R) + 4]))
    print("全集不过的格：", bad or "无")
    print("思考子集不过的格：", tbad or "无")


if __name__ == "__main__":
    main()
