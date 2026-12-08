"""exp020 生成器：随机世界 A + 单参数改动得到 B，使 target 在 level 0..k−1 的行动两版相同、level-k 不同。

用法：python3 gen.py --split dev --per 100 --out out/dev.jsonl
种子：family = 种子；格 ci = k−1；smoke 29,000,000 + ci·100,000 + i；pilot 20,000,000 + …；
      dev 21,000,000 + …；val 22,000,000 + …（i 为该格第 i 对；每个种子内部再按尝试次数派生）。
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import world as W  # noqa: E402
import rules as RL  # noqa: E402

SPLIT_BASE = {"smoke": 29_000_000, "pilot": 20_000_000, "dev": 21_000_000, "val": 22_000_000,
              "diagdev": 23_000_000, "diagval": 24_000_000,
              "r1dev": 31_000_000, "r1val": 32_000_000, "r2dev": 41_000_000, "r2val": 42_000_000}
MAX_TRIES = 3000


def sample_world(rng, k):
    names = rng.sample(W.NAMES, 3)
    places = rng.sample(W.PLACES, 3)
    target = rng.choice(names)
    avail = {}
    for i in names:
        if i == target or rng.random() < 0.6:
            avail[i] = list(places)
        else:
            avail[i] = rng.sample(places, 2)
    base = {i: dict(zip(avail[i], rng.sample(W.BASE_VALS, len(avail[i])))) for i in names}
    w = {i: {j: rng.choices(W.W_VALS, W.W_PROBS)[0] for j in names if j != i} for i in names}
    return dict(names=names, places=places, avail=avail, base=base, w=w, target=target, k=k)


def lv(spec):
    try:
        return W.levels(spec, strict=True)
    except W.Tie:
        return None


def edits(spec):
    """单参数改动空间（冻结）：①某人两处喜好分对调；②某人某处喜好分改成另一个未用的值；③某人对某人的同处分改成另一个值。"""
    out = []
    for i in spec["names"]:
        av = spec["avail"][i]
        for x in range(len(av)):
            for y in range(x + 1, len(av)):
                out.append(("swap", i, av[x], av[y]))
        used = set(spec["base"][i].values())
        for a in av:
            for v in W.BASE_VALS:
                if v not in used:
                    out.append(("base", i, a, v))
        for j in spec["names"]:
            if j != i:
                for v in W.W_VALS:
                    if v != spec["w"][i][j]:
                        out.append(("w", i, j, v))
    return out


def apply_edit(spec, e):
    s = copy.deepcopy(spec)
    if e[0] == "swap":
        _, i, a, b = e
        s["base"][i][a], s["base"][i][b] = s["base"][i][b], s["base"][i][a]
    elif e[0] == "base":
        _, i, a, v = e
        s["base"][i][a] = v
    else:
        _, i, j, v = e
        s["w"][i][j] = v
    return s


def edit_role(spec, e):
    """改动落在谁身上：target 自己 / 他人；w 改动另记方向（他人→target、target→他人、他人之间）。只用于报告分布。"""
    t = spec["target"]
    if e[0] in ("swap", "base"):
        return f"{e[0]}:{'T' if e[1] == t else 'O'}"
    i, j = e[1], e[2]
    return "w:" + ("T→O" if i == t else ("O→T" if j == t else "O→O"))


EDIT_ROLES = None   # None = 不限；修订 R3 第 2 轮：只许改他人参数（edit_role 以 ":O" 或 "O→" 开头）


def make_pair(seed, k, gate=False):
    rng = random.Random(seed)
    for tries in range(1, MAX_TRIES + 1):
        A = sample_world(rng, k)
        LA = lv(A)
        if LA is None or LA[k] == LA[k - 1]:
            continue
        valid = []
        for e in edits(A):
            if EDIT_ROLES is not None and edit_role(A, e) not in EDIT_ROLES:
                continue
            B = apply_edit(A, e)
            LB = lv(B)
            if LB is None:
                continue
            if LB[:k] == LA[:k] and LB[k] != LA[k] and LB[k] != LB[k - 1]:
                valid.append((e, B, LB))
        if not valid:
            continue
        opts = list(A["avail"][A["target"]])
        rng.shuffle(opts)
        if gate:
            XA = dict(spec=A, text="", question="", options=opts)
            valid = [(e, B, LB) for e, B, LB in valid
                     if RL.gate_ok(XA, LA[k], dict(spec=B, text="", question="", options=opts), LB[k])[0]]
            if not valid:
                continue
        e, B, LB = rng.choice(valid)
        tseed = rng.randrange(2**31)
        rec = dict(id=f"k{k}-{seed}", k=k, seed=seed, tries=tries, gate=gate, edit=list(e), edit_role=edit_role(A, e),
                   n_valid_edits=len(valid))
        for tag, S, L in (("A", A, LA), ("B", B, LB)):
            rec[tag] = dict(spec=S, text=W.render(S, tseed), question=W.question(S), options=opts,
                            gold=L[k], levels=L)
        return rec
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True)
    ap.add_argument("--per", type=int, default=100)
    ap.add_argument("--ks", default="1,2,3,4")
    ap.add_argument("--out", required=True)
    ap.add_argument("--gate", action="store_true", help="加承重门；v1 正式集不加，见 readme 修订记录")
    ap.add_argument("--gate-fams", default="D,C", help="进门的族（修订 R2 第 1 轮：D）")
    ap.add_argument("--max-tries", type=int, default=MAX_TRIES)
    ap.add_argument("--edit-roles", default="", help="逗号分隔的 edit_role 白名单（修订 R3）")
    a = ap.parse_args()
    globals()["MAX_TRIES"] = a.max_tries
    if a.edit_roles:
        globals()["EDIT_ROLES"] = set(a.edit_roles.split(","))
    if a.gate:
        RL.GATE_RULES = {n: f for fam in a.gate_fams.split(",") for n, f in RL.FAMILIES[fam].items()}
    base = SPLIT_BASE[a.split]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    stat = Counter()
    with out.open("w") as f:
        for k in map(int, a.ks.split(",")):
            for i in range(a.per):
                seed = base + (k - 1) * 100_000 + i
                rec = make_pair(seed, k, gate=a.gate)
                if rec is None:
                    stat[f"fail_k{k}"] += 1
                    continue
                rec["split"] = a.split
                stat[f"ok_k{k}"] += 1
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    h = hashlib.sha256(out.read_bytes()).hexdigest()
    print(json.dumps(dict(stat), ensure_ascii=False), out, h[:8])


if __name__ == "__main__":
    main()
