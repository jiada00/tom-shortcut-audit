"""exp021 评审② 复算 2：支持度匹配的正解检验、字面出现、δ 边界、部分 TRUE 答题者的检出率。只读。"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, sys, math, copy
from collections import defaultdict, Counter
import numpy as np
FP = _os.path.join(_TA_ROOT, "_build/fprint")
sys.path.insert(0, FP)
import classify as C
items = {}
for l in open(f"{FP}/set/diag.jsonl"):
    it = json.loads(l); items[it["uid"]] = it
meta = json.load(open(f"{FP}/set/strategies.json"))
RES = json.load(open(f"{FP}/results.json"))
CONDS = ["q3-8b", "q35-4b", "q35-9b", "q35-4b-base", "q35-9b-base"]
out = {}
for c in CONDS:
    by = defaultdict(dict)
    for l in open(f"{FP}/out/{c}_logit.jsonl"):
        r = json.loads(l); by[r["base"]][r["pres"]] = r
    out[c] = by
rng = np.random.default_rng(1)
def boot(v, n=2000):
    v = np.array(v, float)
    if len(v) == 0: return (float("nan"),)*3
    b = v[rng.integers(0, len(v), (n, len(v)))].mean(1)
    return v.mean(), np.percentile(b, 2.5), np.percentile(b, 97.5)
def cells(key): return [it for it in items.values() if it["key"] == key]
def supw(it, S):
    """每个选项被多少条表内内容策略支持（按权重求和）。"""
    w = Counter()
    for s in S:
        if s == "TRUE" or C.is_pos(s): continue
        d = it["pred"].get(s)
        if not d: continue
        t = sum(d.values())
        for o, p in d.items(): w[o] += p / t
    return w
def cscore(it, c):
    K = len(it["options"]); acc = np.zeros(K)
    for tag, order in C.presentations(it):
        sc = np.array(out[c][it["uid"]][tag]["scores"]); sc -= sc.mean()
        for j, o in enumerate(order): acc[o] += sc[j]
    return acc / 3

print("## A2 正解的捷径覆盖细看：被『点预测（权重 1）』的表内捷径命中的题比例；正解支持度 vs 干扰项平均支持度")
for key in sorted(meta):
    S = meta[key]["strategies"]; pt, gs, ds = [], [], []
    for it in cells(key):
        g = it["gold"]
        pt.append(any(it["pred"].get(s) and it["pred"][s].get(g, 0) == 1.0 for s in S if s != "TRUE" and not C.is_pos(s)))
        w = supw(it, S); gs.append(w[g]); ds.append(np.mean([w[o] for o in it["options"] if o != g]))
    print(f"{key} | 点命中 {np.mean(pt):.2f} | 正解支持 {np.mean(gs):.2f} | 干扰项均支持 {np.mean(ds):.2f}")

print("\n## B3 支持度匹配：正解 vs『表内支持度 ≥ 正解』的干扰项，正解居中 logit 更高的比例（随机 .50）")
print("若模型只是表内捷径的某种混合，正解对支持度不低于它的干扰项不应占优。")
for c in CONDS:
    row = []
    for dom in ("il", "lb:next", "lb:why", "lk"):
        v = []
        for key in meta:
            if not key.startswith(dom): continue
            S = meta[key]["strategies"]
            for it in cells(key):
                w = supw(it, S); sc = cscore(it, c); g = it["options"].index(it["gold"])
                comp = [j for j, o in enumerate(it["options"]) if j != g and w[o] >= w[it["gold"]] - 1e-9]
                if comp: v.append(np.mean([sc[g] > sc[j] for j in comp]))
        m = boot(v); row.append(f"{dom} {m[0]:.2f} [{m[1]:.2f}–{m[2]:.2f}] n={len(v)}")
    print(c, " | ".join(row))

print("\n## B4 lk 专项：F0≠正解的题上，正解 vs 『第三个选项』（既非 F0 也非正解）居中 logit 胜率（随机 .50）")
for c in CONDS:
    row = []
    for key in ["lk:k1", "lk:k2", "lk:k3", "lk:k4"]:
        f0 = {"lk:k1": "D·截到k−1", "lk:k2": "D·截到k−2"}.get(key, "F0·只答0层")
        v = []
        for it in cells(key):
            d = it["pred"][f0]; fo = max(d, key=d.get)
            if fo == it["gold"]: continue
            sc = cscore(it, c); g = it["options"].index(it["gold"])
            third = [j for j, o in enumerate(it["options"]) if o not in (fo, it["gold"])]
            v.append(np.mean([sc[g] > sc[j] for j in third]))
        m = boot(v); row.append(f"{key} {m[0]:.2f} [{m[1]:.2f}–{m[2]:.2f}] n={len(v)}")
    print(c, " | ".join(row))

print("\n## F 字面出现：选项原文是否在故事里出现（正解 vs 干扰项）")
for key in sorted(meta):
    g, d = [], []
    for it in cells(key):
        g.append(it["gold"] in it["story"]); d += [o in it["story"] for o in it["options"] if o != it["gold"]]
    print(f"{key} | 正解出现 {np.mean(g):.2f} | 干扰项出现 {np.mean(d):.2f}")

print("\n## G δ̂ 撞网格上限 .30 的格数（每条件）；对『不拟合』格放宽 δ 网格到 .6 重判（仅描述，不改判据）")
cnt = Counter(); tot = Counter()
for k, r in RES.items():
    c = k.split("|")[0]; tot[c] += 1
    if r.get("detail", {}).get("delta") == 0.3: cnt[c] += 1
print({c: f"{cnt[c]}/{tot[c]}" for c in tot})
def answers(c, key):
    its = sorted(cells(key), key=lambda x: x["uid"]); ans = []
    for it in its:
        row = []
        for t, _ in C.presentations(it):
            r = out[c][it["uid"]][t]; row.append(None if r.get("letter_mass", 1) < .5 else r["pick"])
        ans.append(row)
    return its, ans
oldD = C.DELTA_GRID.copy()
for k, r in RES.items():
    if r["verdict"] != "无法解释·不拟合": continue
    c, key = k.split("|"); c = c.replace("_logit", "")
    its, ans = answers(c, key); cl = C.Cell(its, meta[key]["strategies"])
    C.DELTA_GRID = np.array([0, .05, .1, .2, .3, .4, .5, .6])
    v = C.classify(cl, ans)
    C.DELTA_GRID = oldD
    print(f"{c} | {key} | 原 ε̂/δ̂ {r['detail']['eps']:.2f}/{r['detail']['delta']:.2f} best={r['detail']['best']} | δ≤.6 → {v['verdict']} ε̂/δ̂ {v.get('eps', float('nan')):.2f}/{v.get('delta', float('nan')):.2f} best={v.get('best')}")

print("\n## H 部分 TRUE 答题者：每题以 p 用 TRUE、否则用该格实测主捷径；δ 如列；ρ=1 ε=.1。每设定 40 人，报判定含 TRUE（真推理 / 混用含 TRUE / 真捷径不可分）的比例")
SETS = {"lk:k3": "F0·只答0层", "lb:next2": "H-last·末个", "lb:why2": "F0-self·只答自己", "il:n3": "F5·末个地名"}
for key, sc in SETS.items():
    cl = C.Cell(cells(key), meta[key]["strategies"]); S = cl.S
    ti, si = S.index("TRUE"), S.index(sc)
    for delta in (0.1, 0.3):
        row = []
        for p in (0.2, 0.35, 0.5, 0.65):
            hit = Counter()
            for _ in range(40):
                a = C.simulate(cl, None, 0.1, rng, rho=1.0, delta=delta, mix=(ti, si, p))
                v = C.classify(cl, a)
                lab = "TRUE" in v["verdict"] or v["cat"] == "真推理"
                hit["含TRUE" if lab else v["cat"]] += 1
            row.append(f"p={p}: 含TRUE {hit['含TRUE']/40:.2f}（其余 {dict((k, x) for k, x in hit.items() if k != '含TRUE')}）")
        print(f"{key} δ={delta} | " + " | ".join(row))
