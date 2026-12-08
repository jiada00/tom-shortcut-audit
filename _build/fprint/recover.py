"""exp021 · 模拟恢复检验 v2（第一阶段闸门，readme §五；v2 按评审① P0-1/2/3、P1-2 改）。

用法：python recover.py [--set set] [--reps 200] [--jobs 6]   写 <set>/recover.json（gate.py 汇总成 .md）
每格（全集 N 题；开思考子集 think_uids 另跑一遍 ε=.25 单策略 / 随机 / 表面）：
  single   每条策略 s × ε ∈ {.05, .10, .25, .40}（ρ = 1，δ = .1），另加 ε = .25、ρ = 0；恢复 = 判出标签恰为 s
  random   纯随机答题者（ε = 1），ρ = 1 与 ρ = 0 各一份 → 判「无法解释」的比例
  mix      TRUE + s，π = .5，ε = .1，ρ = 1 → 判混用 / 判对成分对
  loo      重选题留一：从池里去掉 s 重挑 N 道（同法，池子每格抽 LOO_POOL 题），s 作答（ε = .1），分类时表里无 s
  surface  表外表面答题者（POS·中间、位置先验、SURF·问句重叠、SURF·末提及），ε = .1 → 各类比例
"""
from __future__ import annotations

import argparse
import json
import random
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

import numpy as np

import classify as C
import select_set as SS
import surface as SF

HERE = Path(__file__).resolve().parent
EPS = (0.05, 0.1, 0.25, 0.4)
GATE_EPS = 0.25
LOO_POOL = 3000
SURF_OUT = ["POS·中间", "位置先验", "SURF·问句重叠", "SURF·末提及"]


def load_set(d):
    items = [json.loads(l) for l in open(HERE / d / "diag.jsonl")]
    meta = json.load(open(HERE / d / "strategies.json"))
    cells = defaultdict(list)
    for it in items:
        cells[it["key"]].append(it)
    return cells, meta


def surface_resp(cell, kind, rng):
    """表外表面答题者：f(题序, 呈现序, 呈现顺序) → 呈现位置。"""
    if kind == "POS·中间":
        return lambda i, p, order: len(order) // 2
    if kind == "位置先验":
        pref = rng.dirichlet(np.full(12, 0.5))

        def f(i, p, order):
            w = pref[: len(order)]
            return int(rng.choice(len(order), p=w / w.sum()))
        return f
    fn = {"SURF·问句重叠": lambda it: SF.q_overlap(it["question"], it["options"]),
          "SURF·末提及": lambda it: SF.last_mention(it["story"], it["options"])}[kind]
    tgt = []
    for it in cell.items:
        d = fn(it) or {o: 1 for o in it["options"]}
        cs = [it["options"].index(o) for o in d]
        tgt.append(cs[int(rng.integers(len(cs)))])   # 并列时每题固定挑一个（同一答题者前后一致）
    return lambda i, p, order: order.index(tgt[i])


def run_basic(cell, reps, rng, full=True):
    S = cell.S
    out = dict(single={}, conf={}, random={}, mix={}, surface={})
    for j, s in enumerate(S):
        grid = [(e, 1.0) for e in (EPS if full else (GATE_EPS,))] + [(GATE_EPS, 0.0)]
        for e, rho in grid:
            vs = [C.classify(cell, C.simulate(cell, j, e, rng, rho=rho)) for _ in range(reps)]
            k = f"{s}@{e}" + ("" if rho == 1.0 else "ρ0")
            out["single"][k] = sum(v["verdict"] == s for v in vs) / reps
            out["conf"][k] = dict(Counter(v["verdict"] for v in vs).most_common(6))
    for rho in (1.0, 0.0):
        vs = [C.classify(cell, C.simulate(cell, None, 1.0, rng, rho=rho)) for _ in range(reps)]
        out["random"][f"ρ{rho:g}"] = dict(无法解释=sum(v["cat"] == "无法解释" for v in vs) / reps,
                                         dist=dict(Counter(v["verdict"] for v in vs).most_common(4)))
    for kind in SURF_OUT:
        vs = [C.classify(cell, C.simulate(cell, None, 0.1, rng, other=surface_resp(cell, kind, rng)))
              for _ in range(reps // 2)]
        out["surface"][kind] = dict(cats=dict(Counter(v["cat"] for v in vs)),
                                    true_or_mixtrue=sum(v["cat"] == "真推理" or v.get("sub") == "TRUE+捷径"
                                                        for v in vs) / len(vs),
                                    top=dict(Counter(v["verdict"] for v in vs).most_common(3)))
    if full:
        ti = S.index(C.TRUE)
        for j, s in enumerate(S):
            if j == ti:
                continue
            vs = [C.classify(cell, C.simulate(cell, ti, 0.1, rng, mix=(ti, j, 0.5))) for _ in range(reps // 4)]
            out["mix"][s] = dict(mixed=sum(v["cat"] == "混用" for v in vs) / len(vs),
                                 right_pair=sum(v["verdict"] in (f"混用:{C.TRUE}+{s}", f"混用:{s}+{C.TRUE}")
                                                for v in vs) / len(vs))
    return out


def run_loo(key, S, n, nsep, reps, seed):
    dom, cname = key.split(":")
    rs = random.Random(seed)
    pool = [SF.add_surface(json.loads(l)) for l in open(HERE / "pool" / f"{dom}.jsonl")]
    pool = [it for it in pool if it["cell"] == cname]
    if len(pool) > LOO_POOL:
        pool = rs.sample(pool, LOO_POOL)
    rng = np.random.default_rng(seed)
    nsub = len({it["sub"] for it in pool})
    cap = -(-n // nsub) if nsub > 1 else None
    pairs_all, Dall = SS.diff_matrix(pool, S)
    col = {p: j for j, p in enumerate(pairs_all)}
    out = {}
    for s in S:
        if s == C.TRUE:
            continue
        S2 = [x for x in S if x != s]
        pairs = list(combinations(S2, 2))
        D = Dall[:, [col[p] for p in pairs]]
        chosen, _ = SS.pick(pool, D, pairs, n, nsep, rs, cap)
        items = [pool[i] for i in chosen]
        full, sub = C.Cell(items, S), C.Cell(items, S2)
        j = S.index(s)
        tcol = col[(C.TRUE, s)] if (C.TRUE, s) in col else col[(s, C.TRUE)]
        drate = float(Dall[chosen, tcol].mean())
        tv = []
        for it in items:
            a_, b_ = SS.plan_dist(it, s), SS.plan_dist(it, C.TRUE)
            tv.append(0.5 * sum(abs(a_.get(k, 0) - b_.get(k, 0)) for k in set(a_) | set(b_)))
        vs = [C.classify(sub, C.simulate(full, j, 0.1, rng)) for _ in range(reps // 2)]
        out[s] = dict(diff_vs_true=round(drate, 3), tv_vs_true=round(float(np.mean(tv)), 3),
                      to_other=sum(v["cat"] == "捷径" for v in vs) / len(vs), cats=dict(Counter(v["cat"] for v in vs)),
                      to_true=sum(v["cat"] == "真推理" for v in vs) / len(vs),
                      to_mixtrue=sum(v.get("sub") == "TRUE+捷径" for v in vs) / len(vs),
                      top=dict(Counter(v["verdict"] for v in vs).most_common(3)))
    return out


def do_cell(args):
    key, items, meta, reps, seed, nsep = args
    rng = np.random.default_rng(seed)
    S = meta["strategies"]
    cell = C.Cell(items, S)
    res = dict(n_items=len(items), strategies=S, **run_basic(cell, reps, rng))
    tu = set(meta["think_uids"])
    tcell = C.Cell([it for it in items if it["uid"] in tu], S)
    res["think"] = dict(n_items=len(tcell.items), **run_basic(tcell, reps // 2, rng, full=False))
    res["loo"] = run_loo(key, S, len(items), nsep, reps, seed + 1)
    worst = min(res["single"][f"{s}@{GATE_EPS}"] for s in S)
    print(f"{key}: n={len(items)} M={len(S)} 最差恢复@{GATE_EPS}={worst:.2f} "
          f"随机→无法解释 {res['random']['ρ1']['无法解释']:.2f}/{res['random']['ρ0']['无法解释']:.2f}", flush=True)
    return key, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="set")
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--nsep", type=int, default=8)
    ap.add_argument("--out", default="recover.json")
    ap.add_argument("--seed", type=int, default=2026120202)
    ap.add_argument("--cells", default="")
    a = ap.parse_args()
    cells, meta = load_set(a.set)
    keys = sorted(cells) if not a.cells else a.cells.split(",")
    jobs = [(k, cells[k], meta[k], a.reps, a.seed + 1000 * i, a.nsep) for i, k in enumerate(keys)]
    with ProcessPoolExecutor(a.jobs) as ex:
        out = dict(ex.map(do_cell, jobs))
    json.dump(out, open(HERE / a.set / a.out, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
