"""exp021 · 候选题池 + 策略预测矩阵。

每个题型一个进程（三套规则的模块同名，分进程免冲突）：
    uv run --no-project python _build/fprint/pool.py --dom lk --per 3000
    … --dom il --per 200      … --dom lb --per 150
只 import 既有实验的生成器与规则（只读）；新种子段（见 SEED 表），不与 exp017/019/020 用过的段重叠。
输出 _build/fprint/pool/<dom>.jsonl（不入库），每行一道题（单版本）：
  uid, dom, cell, order, story, question, options, gold, pred: {策略: {选项: 概率}}
策略预测一律写成选项上的分布：确定性规则 = 独点；规则内部「抛硬币 / 候选均分」= 候选上均匀。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent
ROOT = BUILD.parent
OUT = HERE / "pool"

# 新种子段（exp021 专用）。exp017 用过 5.0M/6.0M/8.0M/8.9M（+ 格×1万）；exp019 用过 5.5–5.7M、6.5–6.7M、7.0M、7.9M；
# exp020 用过 20–24M、27–29M、31–32M、41–42M。
SEED = {"il": 9_300_000, "lb": 8_500_000, "lk": 51_000_000}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def unif(opts, cands):
    c = [o for o in dict.fromkeys(cands) if o in opts]
    if not c:
        return None
    return {o: 1 / len(c) for o in c}


def point(opts, a):
    return {a: 1.0} if a in opts else None


# ───────────────────────── il：exp017 状态题 ─────────────────────────
def pool_il(per):
    d = BUILD / "interlock"
    sys.path.insert(0, str(d))
    G = _load("ilgen", d / "gen.py")
    R = _load("ilrules", d / "rules.py")
    R2 = _load("ilr2", ROOT / "docs" / "tasks" / "interlock" / "review" / "r2_rules.py")
    G.SEED_BASE["fp"] = SEED["il"]
    nm = {k.split(" ")[0]: f for k, f in R2.RULES.items()}

    def preds(X, n):
        O = X["options"]
        P = {}
        P["TRUE"] = point(O, X["gold"])
        P["REF·R-z单句追逐"] = point(O, nm["R-z"](X))
        P["R-g·支撑图+锦标赛"] = point(O, nm["R-g"](X))
        P["R-d·支撑图+分叉比文本序"] = point(O, nm["R-d"](X))
        specs, Q = R2.parse(X)
        P["R-a·支撑图无时间(候选均分)"] = unif(O, [v for v, _ in R2.full_chains(specs, Q, n)])
        P["TR-内·少推最内一层"] = point(O, X["layers"][n - 1])
        P["TR-外·少推最外一层"] = point(O, X["suffix_vals"][0])
        P["TR-0·只答现实"] = point(O, X["layers"][0])
        a = R.all_rules2(X)
        P["F6·指针追逐(最晚)"] = point(O, a["F6·追逐[set,latest]"])
        P["F5·提及最多"] = point(O, a["F5·最多"])
        P["F5·末个地名"] = point(O, a["F5·末个地名"])
        P["POS·选项首个"] = point(O, O[0])
        return P

    for ci, (skel, n) in enumerate(G.CELLS):
        for sd in G.seeds_for("fp", ci, per):
            rec = G.gen_one(sd, skel, n, "fp")
            if rec.get("failed"):
                yield dict(uid=f"il-{sd}", failed=True, cell=f"n{n}")
                continue
            for v in ("A", "B"):
                X = rec[v]
                yield dict(uid=f"il-{sd}-{v}", dom="il", cell=f"n{n}", order=n, sub=skel, story=X["story"],
                           question=X["question"], options=X["options"], gold=X["gold"], pred=preds(X, n))


# ───────────────────────── lb：exp019 why / next ─────────────────────────
def pool_lb(per):
    d = BUILD / "loadbear"
    sys.path.insert(0, str(d))
    sys.path.insert(0, str(d / "ph"))
    G = _load("lbgen", d / "gen.py")
    import rules as R  # noqa: E402
    from lib import evaluator, partial_nest  # noqa: E402
    G.BASE["fp"] = SEED["lb"]
    F = R.FAMILIES

    def k_of(c):
        return len(c.Q) if c.qtype == "next" else max(len(p) for p in c.opath.values())

    S = {
        "TRUE": F["EX"]["EX-exact"],
        "AX-d1·接受递归只1层": F["AX"]["AX-d1"],
        "AX-top1·只在顶层查门": F["AX"]["AX-top1"],
        "AX-noaccept·不做接受递归": F["AX"]["AX-noaccept"],
        "PH-spk·静态说话人门": lambda c: c.solve(evaluator(c, gate="spk_static_before")),
        "PH-cutk2·k−2刀递归": lambda c: c.solve(partial_nest(c, "exact", k_of(c) - 2)),
        "G-nogate·不查门": F["G"]["G-nogate"],
        "PC-last·指针追逐最晚": F["PC"]["PC-last"],
        "H-most·提及最多": F["H"]["H-most"],
        "H-last·末个": F["H"]["H-last"],
        "F0-self·只答自己": F["F0"]["F0-self"],
        "POS·选项首个": F["F0"]["F0-first"],
    }

    def preds(X):
        c = R.Ctx(X)
        P = {}
        for name, fn in S.items():
            try:
                dd = fn(c)
                tot = sum(dd.values())
                P[name] = {o: p / tot for o, p in dd.items() if p > 0 and o in X["options"]} or None
            except Exception:  # noqa: BLE001
                P[name] = None
        return P

    for ci, (q, k) in enumerate(G.CELLS):
        ok = i = 0
        while ok < per and i < 3 * per:
            sd = G.seed_of("fp", ci, i)
            i += 1
            rec = G.gen_pair("fp", q, k, sd)
            if rec.get("failed"):
                yield dict(uid=f"lb-{sd}", failed=True, cell=f"{q}{k}")
                continue
            ok += 1
            for v in ("A", "B"):
                X = rec[v]
                yield dict(uid=f"lb-{sd}-{v}", dom="lb", cell=f"{q}{k}", order=k, sub=q, story=X["story"],
                           question=X["question"], options=X["options"], gold=X["gold"], pred=preds(X))


# ───────────────────────── lk：exp020 心智题 ─────────────────────────
LK_RULES = ["D·截到k−1", "D·截到k−2", "F0·只答0层", "D·第k−2步跳过o1", "D·第k−3步跳过T", "C·末步跟人躲人",
            "C·只看人", "X·纳什均衡", "S·跟最喜欢的人", "S·最大数字", "F0·选项首个"]


def pool_lk(per):
    d = BUILD / "levelk"
    sys.path.insert(0, str(d))
    G = _load("lkgen", d / "gen.py")
    import rules as RL  # noqa: E402
    import world as W  # noqa: E402
    allr = {n: f for fam in RL.FAMILIES.values() for n, f in fam.items()}
    for k in (1, 2, 3, 4):
        made = 0
        sd = SEED["lk"] + (k - 1) * 100_000
        while made < per:
            sd += 1
            rng = random.Random(sd)
            S = G.sample_world(rng, k)
            L = G.lv(S)
            if L is None:
                continue
            opts = list(S["avail"][S["target"]])
            rng.shuffle(opts)
            X = dict(spec=S, text=W.render(S, rng.randrange(2**31)), question=W.question(S), options=opts)
            P = {"TRUE": point(opts, L[k])}
            for n in LK_RULES:
                a = allr[n](X)
                P[n] = None if a == RL.NA else point(opts, a)
            made += 1
            yield dict(uid=f"lk-{sd}", dom="lk", cell=f"k{k}", order=k, sub="mind", story=X["text"],
                       question=X["question"], options=opts, gold=L[k], levels=L, pred=P)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dom", required=True, choices=["il", "lb", "lk"])
    ap.add_argument("--per", type=int, required=True)
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    fn = {"il": pool_il, "lb": pool_lb, "lk": pool_lk}[a.dom]
    t0, n, nf = time.time(), 0, 0
    with open(OUT / f"{a.dom}.jsonl", "w") as f:
        for r in fn(a.per):
            if r.get("failed"):
                nf += 1
                continue
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
            if n % 500 == 0:
                print(f"{a.dom} {n} items {time.time() - t0:.0f}s", flush=True)
    print(f"{a.dom} done: {n} items, {nf} failed seeds, {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
