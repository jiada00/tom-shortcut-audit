"""A5 统计补课（exp021，12-03 后补，事后分析）。只读 exp021 冻结题集、results.json 与五条件 logit 输出，不调模型。

1. 低于随机：逐格题级 t 检验（d_i = 题正确率 − 基线），Holm 校正；三种基线：
   chance = 1/K；lit_uni = 在「故事里字面出现过的选项」里均匀挑；lit_freq = 按字面出现次数加权挑。
   后两条就是「挑故事里出现过的选项」这条表外规则（022 §5.5）。另做按题型分层合并检验（每条件 × 题型一个）。
2. 支持度匹配（r2_recalc2 B3 同口径）：逐条件 × 题型，题级胜率 vs .5 的 t 检验，Holm。
3. lk 题级模型：correct ~ k × coinc（coinc = 0 层答案 = 正解），logistic GEE，按题聚类（exchangeable），
   逐条件 + 五条件合并（条件固定效应）。重点是 coinc = 0 子集里 k 的斜率。

用法：uv run --no-project --with numpy --with scipy --with statsmodels --with pandas \
        python _build/gapa/a5/a5_stats.py > _build/gapa/a5/a5_stats.out
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

FP = Path(__import__("os").environ.get("TOMAUDIT_ROOT", ".")) / "_build" / "fprint"
sys.path.insert(0, str(FP))
import classify as CL  # noqa: E402

items = {}
for l in open(FP / "set" / "diag.jsonl"):
    it = json.loads(l)
    items[it["uid"]] = it
meta = json.load(open(FP / "set" / "strategies.json"))
CONDS = ["q3-8b", "q35-4b", "q35-9b", "q35-4b-base", "q35-9b-base"]
EXTRA = [a for a in sys.argv[1:]]   # 额外条件：name=path（A4 的新模型）
paths = {c: Path(__import__("os").environ.get("TOMAUDIT_CACHE", "cache")) / "fprint" / "out" / f"{c}_logit.jsonl" for c in CONDS}  # 随仓还原到 cache/fprint/out/
for e in EXTRA:
    n, p = e.split("=", 1)
    paths[n] = Path(p)
CONDS = list(paths)
out = {}
for c, p in paths.items():
    by = defaultdict(dict)
    for l in open(p):
        r = json.loads(l)
        by[r["base"]][r["pres"]] = r
    out[c] = by


def cells(key):
    return [it for it in items.values() if it["key"] == key]


def holm(ps):
    ps = np.asarray(ps, float)
    o = np.argsort(ps)
    m = len(ps)
    adj = np.empty(m)
    run = 0.0
    for r, i in enumerate(o):
        run = max(run, (m - r) * ps[i])
        adj[i] = min(1.0, run)
    return adj


def lit_counts(it):
    return np.array([it["story"].count(o) for o in it["options"]], float)


def baselines(it):
    K = len(it["options"])
    g = it["options"].index(it["gold"])
    cnt = lit_counts(it)
    m = cnt > 0
    uni = (1 / m.sum() if m[g] else 0.0) if m.any() else 1 / K
    freq = cnt[g] / cnt.sum() if cnt.sum() > 0 else 1 / K
    return 1 / K, uni, freq


def item_acc(c, it):
    return np.mean([out[c][it["uid"]][t]["correct"] for t, _ in CL.presentations(it)])


def ttest_less(d):
    d = np.asarray(d, float)
    if np.allclose(d, d[0]):
        return float("nan"), (0.0 if d[0] < 0 else 1.0)
    t, p = stats.ttest_1samp(d, 0.0, alternative="less")
    return float(t), float(p)


# ───────── 1 低于随机 ─────────
print("## 1 低于随机（题级 t 检验，单侧 H1: 正确率 < 基线；Holm 在所列族内校正）")
print("基线：chance = 1/K；lit_uni = 在字面出现过的选项里均匀挑；lit_freq = 按字面出现次数加权。")
print("族 A = il + lb:next（5 条件 × 5 格 = 25 检验；022 主口径）；族 B = 全部 il + lb（5 × 8 = 40，含 lb:why）。")
print()
print("### 1a 各格基线（与条件无关）")
print("格 | n题 | chance | lit_uni | lit_freq | 正解字面出现比例")
BASE = {}
for key in sorted(meta):
    if key.startswith("lk"):
        continue
    bs = np.array([baselines(it) for it in cells(key)])
    BASE[key] = bs
    lit = np.mean([it["gold"] in it["story"] for it in cells(key)])
    print(f"{key} | {len(bs)} | {bs[:, 0].mean():.3f} | {bs[:, 1].mean():.3f} | {bs[:, 2].mean():.3f} | {lit:.2f}")

rows = []
for c in CONDS:
    for key in sorted(BASE):
        its = cells(key)
        acc = np.array([item_acc(c, it) for it in its])
        for j, bn in enumerate(("chance", "lit_uni", "lit_freq")):
            d = acc - BASE[key][:, j]
            t, p = ttest_less(d)
            rows.append(dict(cond=c, cell=key, base=bn, acc=acc.mean(), b=BASE[key][:, j].mean(), diff=d.mean(), t=t, p=p,
                             famA=not key.startswith("lb:why")))
R = pd.DataFrame(rows)
for bn in ("chance", "lit_uni", "lit_freq"):
    for fam, mask in (("A", R.famA), ("B", np.ones(len(R), bool))):
        sub = R[(R.base == bn) & mask & R.cond.isin(CONDS[:5])].copy()
        sub["p_holm"] = holm(sub.p.values)
        R.loc[sub.index, f"holm_{fam}"] = sub.p_holm
        print(f"\n### 基线 {bn} · 族 {fam}（{len(sub)} 检验，仅五个 Qwen 条件）：Holm 后 p < .05 的格 {int((sub.p_holm < .05).sum())}/{len(sub)}；"
              f"未校正 p < .05 {int((sub.p < .05).sum())}/{len(sub)}")
print()
print("### 1b 逐格明细（acc = 题级正确率均值；diff = acc − 基线；holm_A/B = 对应族内 Holm 校正 p）")
print("条件 | 格 | acc | chance: diff p holmA holmB | lit_uni: b diff p holmA | lit_freq: b diff p holmA")
for (c, key), g in R.groupby(["cond", "cell"], sort=False):
    a = g.set_index("base")
    f = lambda x: "—" if pd.isna(x) else f"{x:.2g}"
    print(f"{c} | {key} | {a.loc['chance', 'acc']:.3f} | {a.loc['chance', 'diff']:+.3f} {f(a.loc['chance', 'p'])} {f(a.loc['chance', 'holm_A'])} {f(a.loc['chance', 'holm_B'])}"
          f" | {a.loc['lit_uni', 'b']:.3f} {a.loc['lit_uni', 'diff']:+.3f} {f(a.loc['lit_uni', 'p'])} {f(a.loc['lit_uni', 'holm_A'])}"
          f" | {a.loc['lit_freq', 'b']:.3f} {a.loc['lit_freq', 'diff']:+.3f} {f(a.loc['lit_freq', 'p'])} {f(a.loc['lit_freq', 'holm_A'])}")

print("\n### 1c 分层合并（每条件 × 题型：把该题型各格的题合在一起做一次 t 检验，题是单位；Holm 在 5 条件 × 3 题型 = 15 检验内）")
print("条件 | 题型 | n题 | chance: diff p holm | lit_uni: diff p holm | lit_freq: diff p holm")
pool = []
for c in CONDS:
    for dom in ("il", "lb:next", "lb:why"):
        accs, bs = [], []
        for key in sorted(BASE):
            if key.startswith(dom):
                accs += [item_acc(c, it) for it in cells(key)]
                bs.append(BASE[key])
        accs, bs = np.array(accs), np.vstack(bs)
        rec = dict(cond=c, dom=dom, n=len(accs))
        for j, bn in enumerate(("chance", "lit_uni", "lit_freq")):
            d = accs - bs[:, j]
            rec[bn + "_d"], rec[bn + "_p"] = d.mean(), ttest_less(d)[1]
        pool.append(rec)
P = pd.DataFrame(pool)
for bn in ("chance", "lit_uni", "lit_freq"):
    m = P.cond.isin(CONDS[:5])
    P.loc[m, bn + "_h"] = holm(P.loc[m, bn + "_p"].values)
for _, r in P.iterrows():
    print(f"{r.cond} | {r.dom} | {r.n} | " + " | ".join(
        f"{r[bn + '_d']:+.3f} {r[bn + '_p']:.2g} {r[bn + '_h'] if not pd.isna(r[bn + '_h']) else float('nan'):.2g}"
        for bn in ("chance", "lit_uni", "lit_freq")))


# ───────── 2 支持度匹配 ─────────
def supw(it, S):
    w = defaultdict(float)
    for s in S:
        if s == "TRUE" or CL.is_pos(s):
            continue
        d = it["pred"].get(s)
        if not d:
            continue
        t = sum(d.values())
        for o, p in d.items():
            w[o] += p / t
    return w


def cscore(it, c):
    K = len(it["options"])
    acc = np.zeros(K)
    for tag, order in CL.presentations(it):
        sc = np.array(out[c][it["uid"]][tag]["scores"])
        sc -= sc.mean()
        for j, o in enumerate(order):
            acc[o] += sc[j]
    return acc / 3


print("\n## 2 支持度匹配（r2_recalc2 B3 同口径：正解 vs 表内支持度 ≥ 正解的干扰项，居中 logit 胜率；双侧 t 检验 vs .5；Holm 在 5 × 4 = 20 检验内）")
print("条件 | 题型 | n题 | 胜率 | t | p | holm")
srows = []
for c in CONDS:
    for dom in ("il", "lb:next", "lb:why", "lk"):
        v = []
        for key in meta:
            if not key.startswith(dom):
                continue
            S = meta[key]["strategies"]
            for it in cells(key):
                w = supw(it, S)
                sc = cscore(it, c)
                g = it["options"].index(it["gold"])
                comp = [j for j, o in enumerate(it["options"]) if j != g and w[o] >= w[it["gold"]] - 1e-9]
                if comp:
                    v.append(np.mean([sc[g] > sc[j] for j in comp]))
        t, p = stats.ttest_1samp(v, .5)
        srows.append(dict(cond=c, dom=dom, n=len(v), m=np.mean(v), t=t, p=p))
S_ = pd.DataFrame(srows)
m = S_.cond.isin(CONDS[:5])
S_.loc[m, "h"] = holm(S_.loc[m, "p"].values)
for _, r in S_.iterrows():
    print(f"{r.cond} | {r.dom} | {r.n} | {r.m:.3f} | {r.t:+.2f} | {r.p:.2g} | {r.h:.2g}")

# ───────── 3 lk 题级模型 ─────────
import statsmodels.api as sm  # noqa: E402
import statsmodels.formula.api as smf  # noqa: E402

print("\n## 3 lk 题级模型：correct ~ k * coinc（logistic GEE，按题聚类，exchangeable；k 取 1–4 的数值）")
print("coinc = 0 层答案（k1 用 D·截到k−1、k2 用 D·截到k−2 的合并标签，同 r2_recalc C 段）= 正解。")
F0 = {"lk:k1": "D·截到k−1", "lk:k2": "D·截到k−2"}
lrows = []
for c in CONDS:
    for key in ["lk:k1", "lk:k2", "lk:k3", "lk:k4"]:
        f0 = F0.get(key, "F0·只答0层")
        for it in cells(key):
            d = it["pred"].get(f0) or it["pred"].get("F0·只答0层")
            fo = max(d, key=d.get)
            for tag, _ in CL.presentations(it):
                lrows.append(dict(cond=c, k=int(key[-1]), coinc=int(fo == it["gold"]), item=it["uid"],
                                  y=int(out[c][it["uid"]][tag]["correct"])))
L = pd.DataFrame(lrows)
print("\n### 3a 描述：按 k × coinc 的正确率（五个 Qwen 条件合并）与题数")
q = L[L.cond.isin(CONDS[:5])]
print(q.groupby(["coinc", "k"]).agg(acc=("y", "mean"), n_items=("item", "nunique")).round(3).to_string())


def gee(df, formula):
    md = smf.gee(formula, groups="item", data=df, family=sm.families.Binomial(), cov_struct=sm.cov_struct.Exchangeable())
    return md.fit()


print("\n### 3b 逐条件：coinc = 0 子集 logit(correct) ~ k 的斜率；全数据交互模型里 k、coinc、k:coinc")
print("条件 | coinc=0: n题 β_k [95%CI] p | 全模型: β_k p · β_coinc p · β_k:coinc p")
for c in CONDS:
    d = L[L.cond == c]
    r0 = gee(d[d.coinc == 0], "y ~ k")
    r1 = gee(d, "y ~ k * coinc")
    ci = r0.conf_int().loc["k"]
    print(f"{c} | {d[d.coinc == 0].item.nunique()} {r0.params['k']:+.3f} [{ci[0]:+.3f}, {ci[1]:+.3f}] {r0.pvalues['k']:.2g}"
          f" | {r1.params['k']:+.3f} {r1.pvalues['k']:.2g} · {r1.params['coinc']:+.3f} {r1.pvalues['coinc']:.2g}"
          f" · {r1.params['k:coinc']:+.3f} {r1.pvalues['k:coinc']:.2g}")
print("\n### 3c 五个 Qwen 条件合并（条件固定效应；按题聚类——同一道题五个条件的作答算一簇）")
r0 = gee(q[q.coinc == 0], "y ~ k + C(cond)")
r1 = gee(q, "y ~ k * coinc + C(cond)")
r2 = gee(q, "y ~ coinc + C(cond)")
ci = r0.conf_int().loc["k"]
print(f"coinc = 0：β_k {r0.params['k']:+.3f} [{ci[0]:+.3f}, {ci[1]:+.3f}] p = {r0.pvalues['k']:.2g}（n题 {q[q.coinc == 0].item.nunique()}）")
print(f"全模型：β_k {r1.params['k']:+.3f} p = {r1.pvalues['k']:.2g}；β_coinc {r1.params['coinc']:+.3f} p = {r1.pvalues['coinc']:.2g}；"
      f"β_k:coinc {r1.params['k:coinc']:+.3f} p = {r1.pvalues['k:coinc']:.2g}")
print(f"只用 coinc（不含 k）：β_coinc {r2.params['coinc']:+.3f} p = {r2.pvalues['coinc']:.2g}")
q9 = L[L.cond.isin(["q35-9b", "q35-9b-base"])]
r9 = gee(q9[q9.coinc == 0], "y ~ k + C(cond)")
ci = r9.conf_int().loc["k"]
print(f"只 9B 两条件 coinc = 0：β_k {r9.params['k']:+.3f} [{ci[0]:+.3f}, {ci[1]:+.3f}] p = {r9.pvalues['k']:.2g}")
