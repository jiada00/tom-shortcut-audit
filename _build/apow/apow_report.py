"""由 $TOMAUDIT_CACHE/apow/{scale,seeds,spec}.json + exp030 primary.json 重算 DONE 里的全部表 → $TOMAUDIT_CACHE/apow/tables.md
用法：uv run --no-project --with numpy python _build/apow/apow_report.py"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, os
import numpy as np

H = _os.path.join(_TA_CACHE, "apow")
P = json.load(open(_os.path.join(_TA_CACHE, "exp030/res/primary.json")))
Sc = json.load(open(f"{H}/scale.json")); Se = json.load(open(f"{H}/seeds.json")); Sp = json.load(open(f"{H}/spec.json"))
CELLS = list(Sc)
NS = ["1", "2", "4", "8", "16", "32", "64"]
fm = lambda x: "—" if x is None else f"{x:g}"
L = []


def tab(h, rows):
    L.append("| " + " | ".join(h) + " |"); L.append("|" + "---|" * len(h))
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    L.append("")


# ---- T1 f*（冻结 verdict / 松口径）
for tgt in ("TRUE", "SHORT"):
    L.append(f"### T1-{tgt}：f*（80% 检出所需的整题替换比例）：冻结 verdict / 松口径(目标分量 95% 下界>0)；— = 看不清\n")
    tab(["格"] + [f"×{n}" for n in NS], [[c] + [f"{fm(Sc[c][n][tgt]['fstar'])} / {fm(Sc[c][n][tgt]['fstar_loose'])}" for n in NS] for c in CELLS])
    L.append(f"### T1b-{tgt}：f* 对应的平均 Δ（80% 检出所需效应大小，松口径）\n")
    tab(["格"] + [f"×{n}" for n in NS], [[c] + [fm(Sc[c][n][tgt]['dstar_loose']) for n in NS] for c in CELLS])


# ---- T2 实测效应 vs 功效
def power_at(c, n, tgt, d, key):
    cv = Sc[c][n][tgt]["curve"]
    pts = sorted((v["dT" if tgt == "TRUE" else "dS"], v[key]) for v in cv.values())
    return float(np.interp(d, [p[0] for p in pts], [p[1] for p in pts]))


def need(c, tgt, d, key):
    if d <= 0:
        return "无正向"
    for n in NS:
        if power_at(c, n, tgt, d, key) >= 0.8:
            return f"×{n}"
    return ">×64"


for tgt, comp, idx in (("TRUE", "dT", 0), ("SHORT", "dS", 1)):
    L.append(f"### T2-{tgt}：实测 M−B0 的 Δ{'T' if idx == 0 else 'S'} 与所需题量（松口径：目标分量 CI 下界>0 的功效≥.8；冻结 verdict 另要求 Δ≥.10 且另一方向上界<.10）\n")
    rows = []
    for c in CELLS:
        m = P[c]["M_vs_B0"]; ps = m["per_seed"]
        pooled = m[comp][0]; s13 = ps["M_s13"][idx]; no13 = (ps["M_s11"][idx] + ps["M_s12"][idx]) / 2
        rows.append([c, f"{pooled:+.2f}", need(c, tgt, pooled, "power_loose"), f"{no13:+.2f}", need(c, tgt, no13, "power_loose"), f"{s13:+.2f}", need(c, tgt, s13, "power_loose"),
                     f"{P[c]['M_vs_B0'][comp][1]:+.2f}..{P[c]['M_vs_B0'][comp][2]:+.2f}"])
    tab(["格", "池化Δ", "需题量", "去 s13", "需题量", "仅 s13", "需题量", "池化 CI(×1)"], rows)
    L.append("**按冻结 verdict（要 Δ≥.10）**：同一条曲线上的功效\n")
    rows = [[c, f"{P[c]['M_vs_B0'][comp][0]:+.2f}"] + [f"{power_at(c, n, tgt, P[c]['M_vs_B0'][comp][0], 'power'):.2f}" for n in NS] for c in CELLS]
    tab(["格", "池化Δ"] + [f"×{n}" for n in NS], rows)

# ---- T3 种子 vs 题量
L.append("### T3：种子数 vs 题量（f*，松口径；het = 计入种子间离散，参数取自 M 三种子的 Δ 的 SD）\n")
for tgt in ("TRUE", "SHORT"):
    for het in ("nohet", "het"):
        L.append(f"**{tgt} · {het}**（各格 f*_loose 的中位数 [最小–最大]；格间 None 记为 >1）\n")
        rows = []
        for N in (1, 2, 4, 16):
            r = [f"×{N}"]
            for ns in (3, 6, 10):
                k = f"N{N}_s{ns}_{tgt}_{het}"
                v = [Se[c][k]["fstar_loose"] if k in Se[c] else None for c in CELLS]
                if all(k in Se[c] for c in CELLS):
                    vv = [9.9 if x is None else x for x in v]
                    r.append(f"{np.median(vv):g} [{min(vv):g}–{max(vv):g}]".replace("9.9", ">1"))
                else:
                    r.append("n/a")
            rows.append(r)
        tab(["题量", "3 种子", "6 种子", "10 种子"], rows)
L.append("M 三种子间 Δ 的 SD（TRUE / SHORT）：" + "，".join(f"{c} {Se[c]['seed_sd']['T']:.3f}/{Se[c]['seed_sd']['S']:.3f}" for c in CELLS) + "\n")

# ---- T4 特异性
L.append("### T4：M−C0（C0 2 种子）。情景 A=C0 取实测 C0−B0 的等效 f；B=C0 无效应；C=C0 与 M 同效应（M 无特异成分，看误报）。数字=M 需要达到的 f（松口径 / 冻结）；— 看不清\n")
for tgt in ("TRUE", "SHORT"):
    L.append(f"**{tgt}**\n")
    rows = []
    for c in CELLS:
        s = Sp[c][tgt]
        r = [c, f"{s['c0_obs_delta']:+.2f}", f"{s['c0_equiv_f']:.2f}"]
        for N in ("1", "4", "16"):
            r.append(" ; ".join(f"{sc}:{fm(s['N'][N][sc]['fstar_loose'])}/{fm(s['N'][N][sc]['fstar'])}" for sc in "AB"))
        r.append(" ; ".join(f"×{N}:{s['N'][N]['C']['power_at_f']['1.0']['power']:.2f}" for N in ("1", "4", "16")))
        rows.append(r)
    tab(["格", "C0−B0 Δ", "C0 等效 f", "×1 A;B", "×4 A;B", "×16 A;B", "C 情景 f=1 时误报"], rows)
open(f"{H}/tables.md", "w").write("\n".join(L))
print("\n".join(L))
