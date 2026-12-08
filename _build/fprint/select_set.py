"""exp021 · 从候选池挑诊断题集 v2（预登记 readme §三；v2 按评审① P0-4、P1-6、P1-7 改）。

用法：python select_set.py --n 40 --nsep 8 --think-n 16 --think-nsep 4 [--seed 0] [--out set]
读 pool/{il,lb,lk}.jsonl，补表面策略（surface.py），写 <out>/diag.jsonl + <out>/strategies.json
每格：
 1. 策略候选 = 题型策略表 + 表面 / 位置策略（顺序 = 合并优先序，TRUE 永远保留）；非位置策略在池里不适用 > 50% 的本格不用。
 2. 「两策略在某题上不同」= 两者在该题都适用，且三次呈现上的作答方案分布总变差 ≥ .5（v2.1：不适用的题不算）。
 3. 池内合并：两策略在池里「不同」的**题族数** < 2·nsep → 合并（保留优先序靠前者）。比例只作描述。
 4. 贪心挑 N 道：每步取「对仍欠 nsep 道的策略对贡献最多」的题；同一题族（A/B 版）只取一版；
    格内有多种骨架（il）时每种骨架至多 ⌈N / 骨架数⌉ 道。
 5. 挑完仍有策略对不同题 < nsep → 合并覆盖最少那一对里优先序靠后的一条，重挑，直到全部满足。
 6. 开思考子集：在选出的 N 道里再按同法挑 think-n 道（nsep = think-nsep），写进 strategies.json 的 think_uids。
"""
from __future__ import annotations

import argparse
import json
import math
import random
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

import classify as C
import surface as SF

HERE = Path(__file__).resolve().parent
DIFF_TV = 0.5
NA_MAX = 0.5


def family(uid):
    return uid.rsplit("-", 1)[0] if uid.endswith(("-A", "-B")) else uid


def plan_dist(it, s):
    d = defaultdict(float)
    for w, pl in C.plans(it, s):
        d[pl] += w
    return d


def applicable(it, s):
    return s == C.TRUE or C.is_pos(s) or bool(it["pred"].get(s))


def differ(it, a, b, cache):
    # v2.1（修订记录 R4）：两条都适用的题才算「不同」；不适用 = 全选项均分，几乎不提供证据
    if not (applicable(it, a) and applicable(it, b)):
        return False
    da = cache.setdefault((it["uid"], a), plan_dist(it, a))
    db = cache.setdefault((it["uid"], b), plan_dist(it, b))
    return 0.5 * sum(abs(da.get(k, 0) - db.get(k, 0)) for k in set(da) | set(db)) >= DIFF_TV


def diff_matrix(items, strats):
    pairs = list(combinations(strats, 2))
    cache = {}
    D = np.array([[differ(it, a, b, cache) for a, b in pairs] for it in items], dtype=bool)
    return pairs, D


def pick(items, D, pairs, n, nsep, rng, cap=None):
    """贪心；D = 题 × 策略对 的「不同」矩阵（只取 pairs 对应列）。"""
    cov = np.zeros(len(pairs))
    chosen, fams, subs = [], set(), defaultdict(int)
    order = list(range(len(items)))
    rng.shuffle(order)
    Df = D.astype(float)
    for _ in range(n):
        need = np.maximum(0, nsep - cov)
        best, bs = None, -1.0
        for i in order:
            it = items[i]
            if family(it["uid"]) in fams or (cap and subs[it["sub"]] >= cap):
                continue
            s = Df[i] @ need + 1e-3 * Df[i].sum()
            if s > bs:
                best, bs = i, s
        if best is None:
            break
        chosen.append(best)
        fams.add(family(items[best]["uid"]))
        subs[items[best]["sub"]] += 1
        cov += Df[best]
    return chosen, cov


def select_cell(items, strats, n, nsep, rng, merged):
    """合并循环：返回 (chosen, strats, cov dict)。"""
    nsub = len({it["sub"] for it in items})
    cap = math.ceil(n / nsub) if nsub > 1 else None
    all_pairs, Dall = diff_matrix(items, strats)
    col = {p: j for j, p in enumerate(all_pairs)}
    while True:
        pairs = list(combinations(strats, 2))
        D = Dall[:, [col[p] for p in pairs]]
        chosen, cov = pick(items, D, pairs, n, nsep, rng, cap)
        bad = sorted((c, p) for p, c in zip(pairs, cov) if c < nsep)
        if not bad:
            return chosen, strats, dict(zip(pairs, cov)), D
        c, (s, t) = bad[0]
        drop = t if t != C.TRUE else s
        keep = s if drop == t else t
        merged[drop] = (keep, f"选题后不同题 {int(c)} < {nsep}")
        strats = [x for x in strats if x != drop]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--nsep", type=int, default=8)
    ap.add_argument("--think-n", type=int, default=16)
    ap.add_argument("--think-nsep", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="set")
    ap.add_argument("--doms", default="il,lb,lk")
    ap.add_argument("--n-cell", default="", help="个别格改题数，如 lb:why2=60,lb:why3=60（v2.1 修订 R5：G1 不过的格加题）")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    outd = HERE / a.out
    outd.mkdir(exist_ok=True)
    meta, sel = {}, []
    ncell = {k: int(v) for k, v in (x.split("=") for x in a.n_cell.split(",") if x)}
    for dom in a.doms.split(","):
        pool = [SF.add_surface(json.loads(l)) for l in open(HERE / "pool" / f"{dom}.jsonl")]
        cells = defaultdict(list)
        for it in pool:
            cells[it["cell"]].append(it)
        for cell, items in sorted(cells.items()):
            names = [s for s in items[0]["pred"] if s not in SF.IN_TABLE] + SF.IN_TABLE
            strats = [s for s in names if s == C.TRUE or C.is_pos(s) or
                      sum(it["pred"].get(s) is None for it in items) / len(items) <= NA_MAX]
            dropped_na = [s for s in names if s not in strats]
            # 池内合并：按「不同」题族数
            pairs, D = diff_matrix(items, strats)
            fam = np.array([family(it["uid"]) for it in items])
            merged, desc = {}, {}
            for j, (s, t) in enumerate(pairs):
                fams = len(set(fam[D[:, j]]))
                desc[f"{s}|{t}"] = dict(fam=fams, rate=round(float(D[:, j].mean()), 4))
                if s in merged or t in merged or t == C.TRUE:
                    continue
                if fams < 2 * a.nsep:
                    merged[t] = (s, f"池内不同题族 {fams} < {2 * a.nsep}（不同率 {D[:, j].mean():.4f}）")
            strats = [s for s in strats if s not in merged]
            n = ncell.get(f"{dom}:{cell}", a.n)
            chosen, strats, cov, Dsel = select_cell(items, strats, n, a.nsep, rng, merged)
            ch = [items[i] for i in chosen]
            # 开思考子集
            tp = list(combinations(strats, 2))
            tD = Dsel[chosen]
            tchosen, tcov = pick(ch, tD, tp, a.think_n, a.think_nsep, rng,
                                 math.ceil(a.think_n / len({it["sub"] for it in ch})) if len({it["sub"] for it in ch}) > 1 else None)
            key = f"{dom}:{cell}"
            vs_true = {s: desc.get(f"{C.TRUE}|{s}") or desc.get(f"{s}|{C.TRUE}") for s in names if s != C.TRUE}
            meta[key] = dict(strategies=strats, merged=merged, dropped_na=dropped_na, pool=len(items),
                             chosen=len(chosen), min_cov=int(min(cov.values())),
                             cov={f"{p[0]}|{p[1]}": int(v) for p, v in cov.items()},
                             vs_true_pool=vs_true,
                             think_uids=[ch[i]["uid"] for i in tchosen], think_min_cov=int(tcov.min()),
                             subs=dict(sorted(defaultdict(int, {s: sum(it["sub"] == s for it in ch)
                                                                for s in {it["sub"] for it in ch}}).items())))
            for it in ch:
                sel.append(dict(it, key=key))
            print(f"{key}: pool {len(items)} → {len(chosen)}; {len(strats)} 策略; 合并 {len(merged)}; "
                  f"最小不同题 {meta[key]['min_cov']}; 思考子集 {len(tchosen)} 最小 {meta[key]['think_min_cov']}",
                  flush=True)
            for t, (s, why) in merged.items():
                print(f"    {t} ≡ {s}  {why}", flush=True)
    with open(outd / "diag.jsonl", "w") as f:
        for it in sel:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    json.dump(meta, open(outd / "strategies.json", "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
