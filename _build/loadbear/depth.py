"""exp019 · 评审① 1/3：逐题量「至少要几层接受递归」D 与「门至少要查到第几层」G，按格报分布。

D = 最小 d ∈ {0..4}，使 depth-d 求解器（rules.mole_fn depthd；d=0 即不递归）答对；都不对记 5+。
G = 最小 n ∈ {1..k}，使「只对前 n 层的人查门」的精确求解器答对；都不对记 k+（理论上 n=k 应对）。
成对版：取 A、B 两版的较大值（两版都要对）。
用法：python depth.py <split>  → out/<split>.depth.json + 打印表
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from rules import Ctx, simulate, _top_scope
from run_rules import load

HERE = Path(__file__).resolve().parent


def correct(c, val):
    d = c.solve(val)
    return d.get(c.it["gold"], 0) == 1.0


def item_DG(it):
    c = Ctx(it)
    D = next((d for d in range(5) if correct(c, simulate(c.t, c.ev, "noaccept" if d == 0 else f"depth{d}"))), 5)
    k = len(c.Q) if c.qtype == "next" else len(c.opath[it["gold"]])
    G = next((n for n in range(1, k + 1) if correct(c, simulate(c.t, c.ev, "exact", scope=_top_scope(c, n)))), k + 1)
    return D, G


def main():
    split = sys.argv[1]
    res = {}
    for r in load(split):
        cell = f'{r["qtype"]}{r["k"]}'
        (Da, Ga), (Db, Gb) = item_DG(r["A"]), item_DG(r["B"])
        e = res.setdefault(cell, dict(D=Counter(), G=Counter()))
        e["D"][max(Da, Db)] += 1
        e["G"][max(Ga, Gb)] += 1
    out = {c: {k: dict(sorted(v.items())) for k, v in e.items()} for c, e in sorted(res.items())}
    json.dump(out, open(HERE / "out" / f"{split}.depth.json", "w"), indent=1)
    print("| 格 | 成对所需接受深度 D 分布 | 成对所需查门层数 G 分布 |\n|---|---|---|")
    for c, e in out.items():
        print(f"| {c} | " + "，".join(f"D{d}:{n}" for d, n in e["D"].items()) + " | " + "，".join(f"G{g}:{n}" for g, n in e["G"].items()) + " |")


if __name__ == "__main__":
    main()
