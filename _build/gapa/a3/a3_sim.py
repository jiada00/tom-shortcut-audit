"""A3（exp021，12-03 后补，事后分析）：实测噪声下的恢复与检出下限 + δ ≤ .6 重判 60 格。只读 exp021 冻结题集与模型输出，不调模型。

分类器原样（classify.py 冻结版，DELTA_GRID ≤ .3）；只换「假答题者」的噪声：用实测 ε̂ / δ̂ / ρ̂。
实测噪声：results.json 里 5 条件 × 12 格中「可判格」（判定不是 无法解释·*）的拟合值；混用格的 ε 取混合拟合的 ε。
每格（key）取它可判实例的中位数作为该格的实测噪声（另报该格最大 δ̂）。

设定（每设定 REPS 人，默认 200）：
  S  single     每条表内策略 s 在实测噪声下作答 → 判出标签恰为 s 的比例（恢复矩阵：理想噪声 ε=.25/δ=.1 vs 实测）
  P  partial    每题以 p 用 TRUE、否则用该格实测主捷径；p ∈ {0,.2,.35,.5,.65,.8,1}，δ ∈ {.1,.2,.3,.45,.6}，ε/ρ = 实测
                → 判定含 TRUE（真推理 / 混用含 TRUE / 真·捷径不可分）的比例；检出下限 = 含TRUE ≥ .8 的最小 p
  X  mix        每个可判的「混用」实例：按其 π̂、ε̂、δ̂、ρ̂ 生成 → 判回混用 / 判回同一对
  O  surface    4 种表外表面答题者（recover.py SURF_OUT）在实测噪声下 → 各类比例（判成「真推理」= 假阳性）
  R  random     ε = 1（ρ = 实测）→ 判「无法解释」的比例
  D  δ ≤ .6 重判：DELTA_GRID 放宽到 {0,.05,…,.6}，60 格全部重判，对照原判定（仅敏感性，不改判据）

用法：uv run --no-project --with numpy python _build/gapa/a3/a3_sim.py [--reps 200] [--jobs 6] [--only S,P,X,O,R,D]
输出：_build/gapa/a3/out/a3.json、a3.md
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FP = Path(__import__("os").environ.get("TOMAUDIT_ROOT", ".")) / "_build" / "fprint"
sys.path.insert(0, str(FP))
import classify as C  # noqa: E402
import recover as RC  # noqa: E402

CONDS = ["q3-8b", "q35-4b", "q35-9b", "q35-4b-base", "q35-9b-base"]
P_GRID = (0.0, 0.2, 0.35, 0.5, 0.65, 0.8, 1.0)
D_GRID = (0.1, 0.2, 0.3, 0.45, 0.6)
WIDE_DELTA = np.array([0, .05, .1, .2, .3, .4, .5, .6])

items = [json.loads(l) for l in open(FP / "set" / "diag.jsonl")]
META = json.load(open(FP / "set" / "strategies.json"))
RES = json.load(open(FP / "results.json"))
CELLS = defaultdict(list)
for it in items:
    CELLS[it["key"]].append(it)


def cell_obj(key):
    return C.Cell(CELLS[key], META[key]["strategies"])


def measured():
    """每格：可判实例的 (ε, δ, ρ) 列表、中位数、主捷径。"""
    per = defaultdict(list)
    best = defaultdict(Counter)
    for k, r in RES.items():
        c, key = k.split("|")
        if r["verdict"].startswith("无法解释"):
            continue
        d = r["detail"]
        eps = d["mix"]["eps"] if r["cat"] == "混用" else d["eps"]
        per[key].append(dict(cond=c.replace("_logit", ""), eps=eps, delta=d["delta"], rho=d["rho"], verdict=r["verdict"],
                             mix=d.get("mix") if r["cat"] == "混用" else None))
        if d["best"] != C.TRUE:
            best[key][d["best"]] += 1
    for k, r in RES.items():       # 主捷径：不可判格也计 best（只用于 P 设定选捷径）
        c, key = k.split("|")
        if r["verdict"].startswith("无法解释") and r.get("detail", {}).get("best") and r["detail"]["best"] != C.TRUE:
            best[key][r["detail"]["best"]] += 0.5
    out = {}
    for key in sorted(CELLS):
        L = per[key]
        out[key] = dict(n_judgeable=len(L), inst=L,
                        eps=float(np.median([x["eps"] for x in L])), delta=float(np.median([x["delta"] for x in L])),
                        rho=float(np.median([x["rho"] for x in L])), delta_max=float(max(x["delta"] for x in L)),
                        main=best[key].most_common(1)[0][0])
    return out


def contains_true(v):
    return v["cat"] == "真推理" or "TRUE" in v["verdict"]


# ───── worker 任务（每个任务 = 一格 × 一设定 × REPS 人）─────
def job(args):
    kind, key, par, reps, seed = args
    rng = np.random.default_rng(seed)
    cl = cell_obj(key)
    S = cl.S
    cnt = Counter()
    for _ in range(reps):
        if kind == "S":
            a = C.simulate(cl, S.index(par["s"]), par["eps"], rng, rho=par["rho"], delta=par["delta"])
            v = C.classify(cl, a)
            cnt["hit" if v["verdict"] == par["s"] else v["cat"]] += 1
        elif kind == "P":
            ti, si = S.index(C.TRUE), S.index(par["s"])
            a = C.simulate(cl, None, par["eps"], rng, rho=par["rho"], delta=par["delta"], mix=(ti, si, par["p"]))
            v = C.classify(cl, a)
            cnt["含TRUE" if contains_true(v) else v["cat"]] += 1
        elif kind == "X":
            j, k = S.index(par["pair"][0]), S.index(par["pair"][1])
            a = C.simulate(cl, None, par["eps"], rng, rho=par["rho"], delta=par["delta"], mix=(j, k, par["pi"]))
            v = C.classify(cl, a)
            same = v["cat"] == "混用" and set(v["verdict"].split(":", 1)[1].split("+")) == set(par["pair"])
            cnt["同对" if same else ("混用异对" if v["cat"] == "混用" else v["cat"])] += 1
        elif kind == "O":
            f = RC.surface_resp(cl, par["s"], rng)
            a = C.simulate(cl, None, par["eps"], rng, rho=par["rho"], delta=par["delta"], other=f)
            cnt[C.classify(cl, a)["cat"]] += 1
        elif kind == "R":
            a = C.simulate(cl, 0, 1.0, rng, rho=par["rho"], delta=0.0)
            cnt[C.classify(cl, a)["cat"]] += 1
    return kind, key, par, dict(cnt)


def rejudge():
    """δ ≤ .6 重判 60 格（只读模型输出；格式错误口径同 analyze：letter_mass < .5 → None）。"""
    out = {}
    logs = {}
    for c in CONDS:
        by = defaultdict(dict)
        for l in open(FP / "out" / f"{c}_logit.jsonl"):
            r = json.loads(l)
            by[r["base"]][r["pres"]] = r
        logs[c] = by
    old = C.DELTA_GRID.copy()
    for k, r in RES.items():
        c, key = k.split("|")
        c = c.replace("_logit", "")
        its = CELLS[key]
        ans = [[None if logs[c][it["uid"]][t].get("letter_mass", 1) < .5 else logs[c][it["uid"]][t]["pick"]
                for t, _ in C.presentations(it)] for it in its]
        cl = C.Cell(its, META[key]["strategies"])
        v0 = C.classify(cl, ans)
        C.DELTA_GRID = WIDE_DELTA
        v1 = C.classify(cl, ans)
        C.DELTA_GRID = old
        out[k] = dict(orig=r["verdict"], recheck=v0["verdict"], wide=v1["verdict"], cat_orig=r["cat"], cat_wide=v1["cat"],
                      d0=v0.get("delta"), d1=v1.get("delta"), e0=v0.get("eps"), e1=v1.get("eps"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--only", default="S,P,X,O,R,D")
    a = ap.parse_args()
    only = set(a.only.split(","))
    t0 = time.time()
    MZ = measured()
    tasks = []
    seed = 20261203
    for key, m in MZ.items():
        nz = dict(eps=m["eps"], delta=m["delta"], rho=m["rho"])
        if "S" in only:
            for s in META[key]["strategies"]:
                tasks.append(("S", key, dict(s=s, **nz), a.reps, seed := seed + 1))
        if "P" in only:
            for p in P_GRID:
                for d in D_GRID:
                    tasks.append(("P", key, dict(s=m["main"], p=p, eps=m["eps"], rho=m["rho"], delta=d), a.reps, seed := seed + 1))
        if "X" in only:
            for x in m["inst"]:
                if x["mix"]:
                    tasks.append(("X", key, dict(cond=x["cond"], pair=x["mix"]["pair"], pi=x["mix"]["pi"], eps=x["mix"]["eps"],
                                                 delta=x["delta"], rho=x["rho"]), a.reps, seed := seed + 1))
        if "O" in only:
            for s in RC.SURF_OUT:
                tasks.append(("O", key, dict(s=s, **nz), a.reps, seed := seed + 1))
        if "R" in only:
            tasks.append(("R", key, dict(rho=m["rho"]), a.reps, seed := seed + 1))
    res = []
    with ProcessPoolExecutor(a.jobs) as ex:
        for n, r in enumerate(ex.map(job, tasks, chunksize=1)):
            res.append(r)
            if n % 50 == 0:
                print(f"{n}/{len(tasks)} {time.time() - t0:.0f}s", flush=True)
    D = rejudge() if "D" in only else {}
    OUT = HERE / "out"
    OUT.mkdir(exist_ok=True)
    js = dict(reps=a.reps, measured={k: {x: v for x, v in m.items() if x != "inst"} | {"inst": m["inst"]} for k, m in MZ.items()},
              results=[dict(kind=k, key=key, par=p, cnt=c) for k, key, p, c in res], rejudge=D, secs=round(time.time() - t0))
    (OUT / "a3.json").write_text(json.dumps(js, ensure_ascii=False, indent=1))
    report(js, OUT / "a3.md")
    print(f"done {time.time() - t0:.0f}s")


def report(js, path):
    R = a3 = js["results"]
    reps = js["reps"]
    L = ["# A3 实测噪声下的恢复与检出下限（a3_sim.py 自动生成）", "",
         f"每设定 {reps} 人。分类器原样（DELTA_GRID ≤ .3）。实测噪声 = 该格可判实例的中位数。", "",
         "## 实测噪声", "", "格 | 可判实例 | ε̂ 中位 | δ̂ 中位 | δ̂ 最大 | ρ̂ 中位 | 主捷径（P 设定用）", "|---|---|---|---|---|---|---|"]
    for k, m in js["measured"].items():
        L.append(f"{k} | {m['n_judgeable']} | {m['eps']:.3f} | {m['delta']:.2f} | {m['delta_max']:.2f} | {m['rho']:.2f} | {m['main']}")
    S = [r for r in R if r["kind"] == "S"]
    if S:
        L += ["", "## S 单策略恢复（实测噪声）", "", "格 | 策略数 | 恢复率中位 | 最差（策略 · 率） | 恢复 ≥ .80 的策略数 | 判成真推理（非 TRUE 策略）最高", "|---|---|---|---|---|---|"]
        by = defaultdict(list)
        for r in S:
            by[r["key"]].append(r)
        for k, rs in by.items():
            rate = [(r["cnt"].get("hit", 0) / reps, r["par"]["s"]) for r in rs]
            fp = max((r["cnt"].get("真推理", 0) / reps for r in rs if r["par"]["s"] != C.TRUE), default=0)
            w = min(rate)
            L.append(f"{k} | {len(rs)} | {np.median([x for x, _ in rate]):.2f} | {w[1]} · {w[0]:.2f} | {sum(x >= .8 for x, _ in rate)} | {fp:.3f}")
        L += ["", "TRUE 自身的恢复率：" + "；".join(f"{r['key']} {r['cnt'].get('hit', 0) / reps:.2f}" for r in S if r["par"]["s"] == C.TRUE)]
    P = [r for r in R if r["kind"] == "P"]
    if P:
        L += ["", "## P 部分真推理检出（判定含 TRUE 的比例；ε、ρ 取实测，δ 如列）", "",
              "格 | 主捷径 | δ | " + " | ".join(f"p={p}" for p in P_GRID) + " | 检出下限 p（≥ .8）", "|---|---|---|" + "---|" * (len(P_GRID) + 1)]
        by = defaultdict(dict)
        for r in P:
            by[(r["key"], r["par"]["delta"])][r["par"]["p"]] = r["cnt"].get("含TRUE", 0) / reps
        for (k, d), row in sorted(by.items()):
            lim = next((p for p in P_GRID if row[p] >= .8), None)
            L.append(f"{k} | {js['measured'][k]['main']} | {d} | " + " | ".join(f"{row[p]:.2f}" for p in P_GRID) + f" | {lim if lim is not None else '> 1'}")
    X = [r for r in R if r["kind"] == "X"]
    if X:
        L += ["", "## X 混用实例按实测参数生成 → 判回", "", "条件 | 格 | 对 | π̂ | ε̂ | δ̂ | 判回同对 | 混用异对 | 其他", "|---|---|---|---|---|---|---|---|---|"]
        for r in X:
            p, c = r["par"], r["cnt"]
            L.append(f"{p['cond']} | {r['key']} | {'+'.join(p['pair'])} | {p['pi']:.1f} | {p['eps']:.2f} | {p['delta']:.2f} | "
                     f"{c.get('同对', 0) / reps:.2f} | {c.get('混用异对', 0) / reps:.2f} | {dict((k, v) for k, v in c.items() if k not in ('同对', '混用异对'))}")
    O = [r for r in R if r["kind"] == "O"]
    if O:
        L += ["", "## O 表外表面答题者（实测噪声）→ 各类比例", "", "格 | 答题者 | 真推理 | 捷径 | 混用 | 无法解释", "|---|---|---|---|---|---|"]
        for r in O:
            c = r["cnt"]
            L.append(f"{r['key']} | {r['par']['s']} | " + " | ".join(f"{c.get(x, 0) / reps:.2f}" for x in ("真推理", "捷径", "混用", "无法解释")))
    Rr = [r for r in R if r["kind"] == "R"]
    if Rr:
        L += ["", "## R 纯随机答题者 → 判「无法解释」的比例", "", "；".join(f"{r['key']} {r['cnt'].get('无法解释', 0) / reps:.2f}" for r in Rr)]
    D = js["rejudge"]
    if D:
        ch = {k: v for k, v in D.items() if v["wide"] != v["orig"]}
        cc = {k: v for k, v in D.items() if v["cat_wide"] != v["cat_orig"]}
        mism = [k for k, v in D.items() if v["recheck"] != v["orig"]]
        L += ["", "## D δ ≤ .6 重判 60 格（仅敏感性，不改判据）", "",
              f"原网格复算与 results.json 不一致：{len(mism)} 格 {mism if mism else ''}；放宽后判定标签变 {len(ch)}/60，类别变 {len(cc)}/60；"
              f"放宽后判「真推理」或含 TRUE 的格：{[k for k, v in D.items() if 'TRUE' in v['wide'] or v['cat_wide'] == '真推理'] or '无'}", "",
              "格 | 原判定 | δ ≤ .6 判定 | 原 ε̂/δ̂ | 新 ε̂/δ̂", "|---|---|---|---|---|"]
        f = lambda x: "—" if x is None else f"{x:.2f}"
        for k, v in ch.items():
            L.append(f"{k} | {v['orig']} | {v['wide']} | {f(v['e0'])}/{f(v['d0'])} | {f(v['e1'])}/{f(v['d1'])}")
    Path(path).write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
