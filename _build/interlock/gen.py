"""exp017 · 层间咬合生成器。

一题 = 一对（A/B）。v2 结构见 docs/experiments/exp017-interlock/readme.md §三：主链 α（α_1 字面 u，其余读时取值）、
影子链 β（字面 w 起头）、补位句、同形诱饵、铺垫句、前缀修补句；D 方式对调 α_j 两人名（降级），P 方式对调 ρ_j 两人名（升级）；
时间序为满足语义先后约束的随机拓扑排序。
全部判定（金标、咬合链、必要集、k_min、前缀判据）都由 core.py 在 delcheck 上重算，生成器只负责提议。
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import core as C  # noqa: E402
import tpl as T  # noqa: E402

VERSION = "interlock-v2"
MIN_OPTS = 8          # 选项 = 文中出现过的全部地名（字面或别称），不足 8 个就多加铺垫句
SEED_BASE = {"pilot": 8_000_000, "dev": 5_000_000, "val": 6_000_000, "smoke": 8_900_000}
CELLS = [(s, n) for s in ("S1", "S2", "S3", "S5", "S6") for n in (3, 4)]
ROLES_REQ = {"staged": ["sp", "pa", "ea"], "letter": ["w", "r", "c"], "pretend": ["sp", "h"],
             "intel": ["sp", "h", "ea"], "misaddr": ["sp", "it", "hr"], "caught": ["ow", "ca"],
             "relay": ["sp", "h"], "ont": ["g"], "report": ["sp", "h"]}
ROLES_OPT = {"staged": ["tp"], "letter": ["acc"], "pretend": ["wt"], "misaddr": ["wt"], "caught": ["ea"]}


# ---------------------------------------------------------------- 角色与读时取值
def rand_roles(rng, kind, people, p_opt=.35):
    need = ROLES_REQ[kind] + [r for r in ROLES_OPT.get(kind, []) if rng.random() < p_opt]
    if len(need) > len(people):
        need = ROLES_REQ[kind]
    names = rng.sample(people, len(need))
    return dict(zip(need, names))


def rand_sigma(rng, kind, roles, people):
    a = C.actor({"kind": kind, "roles": roles})
    if C.SIGMA_SHAPE[kind] == "single":
        return [a]
    pool = [p for p in people if p != a]
    # 被读的人优先取本句里的人（让名字集合不泄露），其次任意人
    inside = [p for p in roles.values() if p != a]
    b = rng.choice(inside) if (inside and rng.random() < .5) else rng.choice(pool)
    return [a, b]


def make(kind, roles, v=None, sigma=None, orig=None, about=None, tag=""):
    s = {"id": "", "kind": kind, "roles": dict(roles), "v": v, "tag": tag}
    if sigma is not None:
        s["sigma"] = list(sigma)
    if orig is not None:
        s["orig"] = orig
    if about is not None:
        s["about"] = list(about)
    return s


def find_device(rng, kind, path, people, lazy, vals, tries=400, avoid_sigma=()):
    """随机找一组角色，使该种装置支持 path。lazy=True → 读时取值，否则取 vals() 的字面值。"""
    for _ in range(tries):
        roles = rand_roles(rng, kind, people)
        sigma = rand_sigma(rng, kind, roles, people) if lazy else None
        if sigma is not None and (sigma == list(path) or tuple(sigma) in avoid_sigma):
            continue
        orig = vals() if kind == "letter" else None
        s = make(kind, roles, None if lazy else vals(), sigma, orig)
        if C.supports(s, path):
            return s
    return None


def swap_names(spec, a, b):
    m = {a: b, b: a}
    f = lambda x: m.get(x, x)  # noqa: E731
    s = json.loads(json.dumps(spec))
    s["roles"] = {k: ([f(y) for y in v] if isinstance(v, list) else f(v)) for k, v in s["roles"].items()}
    for k in ("sigma", "about"):
        if k in s:
            s[k] = [f(x) for x in s[k]]
    return s


def names_in(spec):
    return C.people_of(spec)


def make_twin(rng, spec, path, tries=60):
    """同形诱饵：同种装置、同一组人名、角色换位，不支持 path。"""
    ppl = names_in(spec)
    slots = list(spec["roles"].keys())
    for _ in range(tries):
        perm = rng.sample(ppl, len(ppl))
        roles = dict(zip(slots, perm[:len(slots)]))
        t = make(spec["kind"], roles, spec["v"], None, spec.get("orig"), tag=spec["tag"].replace("alpha", "twin"))
        if C.is_lazy(spec):
            a = C.actor(t)
            if len(spec["sigma"]) == 2:
                cand = [p for p in ppl if p != a]
                t["sigma"] = [a, rng.choice(cand)]
            else:
                t["sigma"] = [a]
            if t["sigma"] == spec["sigma"] and t["roles"] == spec["roles"]:
                continue
        if t["roles"] == spec["roles"]:
            continue
        if not C.supports(t, path):
            return t
    return None


# ---------------------------------------------------------------- 一题
def choose_kinds(rng, skel, n):
    top = C.KIND_OF[skel]
    lazy_rest = [k for k in C.LAZY_KINDS if k != top]
    mids = rng.sample(lazy_rest, n - 2)
    base_pool = [k for k in C.DEVICE_KINDS if k != top and k not in mids]
    base = rng.choice(base_pool)
    return [base] + mids + [top]          # kinds[0] = α_1 … kinds[n-1] = α_n


def beta_kinds(rng, ks):
    """β_1..β_m 的装置种类：ks 的一个随机排列，位置 ≥2 必须能读时取值。"""
    for _ in range(30):
        p = rng.sample(ks, len(ks))
        if all(k in C.LAZY_KINDS for k in p[1:]):
            return p
    return list(ks)


def topo_shuffle(rng, items, before):
    """随机拓扑排序：before = [(x, y)] 表示 x 必须早于 y（按对象 id）。"""
    pred = {id(x): set() for x in items}
    for x, y in before:
        pred[id(y)].add(id(x))
    out, placed = [], set()
    left = list(items)
    while left:
        ready = [x for x in left if pred[id(x)] <= placed]
        x = rng.choice(ready)
        out.append(x)
        placed.add(id(x))
        left.remove(x)
    return out


def build_chain(rng, kinds, top_path, names, lit_v, other, avoid):
    """自顶向下造一条链：kinds[-1] 支持 top_path，kinds[0] 取字面值 lit_v，其余读时取值。返回 (specs, paths)。"""
    m = len(kinds)
    out, paths = [None] * m, [None] * m
    path = list(top_path)
    used = set(avoid)
    for k in range(m - 1, -1, -1):
        lazy = k > 0
        s = find_device(rng, kinds[k], path, names, lazy, (lambda: lit_v) if k == 0 else other, avoid_sigma=used)
        if s is None:
            return None, None
        if kinds[k] == "letter" and not lazy:
            s["v"] = lit_v
            s["orig"] = other()
        out[k], paths[k] = s, list(path)
        if lazy:
            used.add(tuple(s["sigma"]))
            path = list(s["sigma"])
    return out, paths


def build_pair(rng, skel, n, mode=None):
    """mode = D（降级：B 把 α_j 两个人名对调，α_j 失效，影子链 β 接手）
            或 P（升级：A 里 ρ_j 不支持 π_j，B 对调 ρ_j 两个人名后它支持 π_j，读影子链 β 的值）。"""
    mode = mode or rng.choice("DP")
    names = rng.sample(T.NAMES, rng.choice([6, 7, 7, 8]))
    while True:
        Q = [rng.choice(names) for _ in range(n)]
        if all(Q[i] != Q[i + 1] for i in range(n - 1)):
            break
    pool = T.VALUES[:]
    rng.shuffle(pool)
    u, w = pool.pop(), pool.pop()
    rest = pool[:]

    def other():
        return rest[rng.randrange(len(rest))]

    kinds = choose_kinds(rng, skel, n)
    alpha, paths = build_chain(rng, kinds, Q, names, u, other, {tuple(Q)})
    if alpha is None:
        return None, "alpha"
    for k, s in enumerate(alpha):
        s["tag"] = f"alpha{k + 1}"
    j = rng.randint(1, n)
    avoid = {tuple(x) for x in paths} | {tuple(Q)}
    # —— 影子链 β 与对调句
    if mode == "D":
        bk = beta_kinds(rng, kinds[:j - 1]) + [kinds[j - 1]]
        beta, _ = build_chain(rng, bk, paths[j - 1], names, w, other, avoid)
        if beta is None:
            return None, "beta"
        rho = None
        target = alpha[j - 1]
    else:
        # ρ_j^B：kinds[j-1] 种、支持 π_j；j=1 取字面 w，否则读时取值（σ 不与任何 π 重合）
        rB = find_device(rng, kinds[j - 1], paths[j - 1], names, j > 1, lambda: w, avoid_sigma=avoid)
        if rB is None:
            return None, "rho"
        if kinds[j - 1] == "letter" and j == 1:
            rB["v"], rB["orig"] = w, other()
        ppl = names_in(rB)
        prs = [(a, b) for x, a in enumerate(ppl) for b in ppl[x + 1:]]
        rng.shuffle(prs)
        rA = None
        for a, b in prs:
            c = swap_names(rB, a, b)
            if not C.supports(c, paths[j - 1]):
                rA = (c, a, b)
                break
        if rA is None:
            return None, "swap"
        beta = []
        if j > 1:
            bk = beta_kinds(rng, kinds[:j - 1])
            beta, _ = build_chain(rng, bk, rB["sigma"], names, w, other, avoid | {tuple(rB["sigma"])})
            if beta is None:
                return None, "beta"
        rho = rA[0]
        rho["tag"] = f"rho{j}"
        target = rho
    for k, s in enumerate(beta):
        s["tag"] = f"beta{k + 1}"
    # —— 补位句：字面值，支持 π_k，早于 α_k（不是每层都有，第 j 层不放）
    comps = {}
    for k in range(n):
        if k == j - 1 or rng.random() < .35:
            continue
        s = find_device(rng, rng.choice(C.DEVICE_KINDS), paths[k], names, False, other)
        if s is not None:
            s["tag"] = f"comp{k + 1}"
            comps[k] = s
    # —— 同形诱饵（α_k 的同一组人、角色换位、不支持 π_k），落在 α_{k-1} 与 α_{k+1} 之间，前后随机
    twins = {}
    for k in range(n):
        t = make_twin(rng, alpha[k], paths[k]) if rng.random() < .8 else None
        if t is not None:
            if not C.is_lazy(t):
                t["v"] = other()
            twins[k] = t
    # —— 铺垫句
    setups = []

    def n_lit():
        xs = set()
        for x in alpha + beta + list(comps.values()) + list(twins.values()) + setups + ([rho] if rho else []):
            xs.update(y for y in (x.get("v"), x.get("orig")) if y)
        return len(xs)
    k_setup = rng.choice([1, 2])
    while len(setups) < k_setup or (n_lit() < MIN_OPTS and len(setups) < 6):
        kd = rng.choice(["relay", "ont", "report"])
        roles = rand_roles(rng, kd, names)
        if kd == "ont":
            roles["g"] = rng.sample(names, 2)
        about = [rng.choice([p for p in names if p not in (roles.get("sp"), roles.get("h"))])] if kd == "report" else None
        setups.append(make(kd, roles, other(), about=about, tag="setup"))
    # —— 时间序：随机拓扑排序
    items = alpha + beta + list(comps.values()) + list(twins.values()) + setups + ([rho] if rho else [])
    bef = [(alpha[k], alpha[k + 1]) for k in range(n - 1)]
    bef += [(beta[k], beta[k + 1]) for k in range(len(beta) - 1)]
    if mode == "D":
        bef.append((beta[-1], alpha[j - 1]))
    else:
        bef.append((alpha[j - 1], rho))
        if j < n:
            bef.append((rho, alpha[j]))
        if beta:
            bef.append((beta[-1], rho))
    bef += [(c, alpha[k]) for k, c in comps.items()]
    for k, t in twins.items():
        if k > 0:
            bef.append((alpha[k - 1], t))
        if k < n - 1:
            bef.append((t, alpha[k + 1]))
    seq = topo_shuffle(rng, items, bef)
    # —— A / B
    if mode == "D":
        ppl = names_in(target)
        prs = [(a, b) for x, a in enumerate(ppl) for b in ppl[x + 1:]]
        rng.shuffle(prs)
        swapped = None
        for a, b in prs:
            c = swap_names(target, a, b)
            if C.is_lazy(c) and c["sigma"] == paths[j - 1]:
                continue
            if not C.supports(c, paths[j - 1]):
                swapped = (c, a, b)
                break
        if swapped is None:
            return None, "swap"
        seqA = [json.loads(json.dumps(s)) for s in seq]
        seqB = [json.loads(json.dumps(swapped[0] if s is target else s)) for s in seq]
        sw = [swapped[1], swapped[2]]
    else:
        seqA = [json.loads(json.dumps(s)) for s in seq]
        rB["tag"] = rho["tag"]
        seqB = [json.loads(json.dumps(rB if s is target else s)) for s in seq]
        sw = [rA[1], rA[2]]
    swap_pos = seq.index(target)
    gA, gB = C.gold(seqA, Q), C.gold(seqB, Q)
    if gA != u or gB != w:
        return None, "gold"
    # —— 前缀修补：插在该前缀最后一个支持句之后的随机位置
    outsiders = [p for p in names if p not in Q]
    for i in range(n):
        pv = [C.belief(sq, Q[:i])[0] for sq in (seqA, seqB)]
        if pv[0] != gA and pv[1] != gB:
            continue
        if not outsiders:
            return None, "fix"
        v = other()
        if i == 0:
            s = make("ont", {"g": [rng.choice(outsiders)]}, v, tag="fix0")
        elif i == 1:
            s = make("relay", {"sp": rng.choice(outsiders), "h": Q[0]}, v, tag="fix1")
        else:
            s = make("report", {"sp": rng.choice(outsiders), "h": Q[0]}, v, about=Q[1:i], tag=f"fix{i}")
        lo = 1 + max([x for x in range(len(seqA)) if C.supports(seqA[x], Q[:i]) or C.supports(seqB[x], Q[:i])],
                     default=-1)
        pos = rng.randint(lo, len(seqA))
        seqA.insert(pos, json.loads(json.dumps(s)))
        seqB.insert(pos, json.loads(json.dumps(s)))
        if pos <= swap_pos:
            swap_pos += 1
    for sq in (seqA, seqB):
        for i, s in enumerate(sq):
            s["id"] = f"e{i + 1}"
    meta = dict(Q=Q, j=j, mode=mode, kinds=kinds, u=u, w=w, swap=sw, swap_id=seqA[swap_pos]["id"], names=names)
    return (seqA, seqB, meta), "ok"


# ---------------------------------------------------------------- 验收（结构）
def interlock(specs, Q, n):
    """咬合的机器判定：返回 dict 与是否通过。"""
    tr = C.trace(specs, Q)
    by = {s["id"]: s for s in specs}
    ids = [x for x, _ in tr]
    an = C.analyse(specs, Q, kmax=n)
    kinds = [by[x]["kind"] if x in by else "init" for x in ids]
    ok_len = len(ids) == n and "init" not in ids
    ok_kind = len(set(kinds)) == len(kinds)
    ok_lit = ok_len and (not C.is_lazy(by[ids[-1]]) or by[ids[-1]]["kind"] == "letter")
    ok_N = all(x in an["N"] for x in ids)
    ok_k = an["k_min"] is None or an["k_min"] >= n
    pref, suff = C.layers(specs, Q)
    prefix_ok = all(pref[n] != p for p in pref[:n])
    strong = prefix_ok and all(pref[n] != s for s in suff)
    sup = [C.belief(specs, Q[:i])[1] for i in range(1, n + 1)]
    r = len({x for x in sup if x != "init"})
    d = dict(trace=ids, trace_paths=[p for _, p in tr], trace_kinds=kinds, N=an["N"], k_min=an["k_min"],
             gold=an["gold"], layers=pref, suffix_vals=suff, prefix_ok=prefix_ok, strong=strong, r=r, supports=sup,
             ok=dict(len=ok_len, kind=ok_kind, lit=bool(ok_lit), N=ok_N, kmin=ok_k, prefix=prefix_ok))
    return d, all(d["ok"].values())


# ---------------------------------------------------------------- 渲染
def render_pair(rng, seqA, seqB, Q, names):
    m = len(seqA)
    days = sorted(rng.sample(range(1, 2 * m + 2), m))
    # 文本次序：按时间，个别句子挪后（用「回头说」）
    order = list(range(m))
    for i in range(m):
        if rng.random() < .2:
            x = order.pop(order.index(i))
            order.insert(rng.randint(order.index(i - 1) + 1 if i > 0 and (i - 1) in order else 0, len(order)), x)
    params = [dict(var=rng.randrange(2), lit_v=rng.random() < .5, lit_o=rng.random() < .5, sig=rng.randrange(3))
              for _ in range(m)]
    out = []
    for seq in (seqA, seqB):
        sents = []
        maxday = 0
        for i in order:
            s, p = seq[i], params[i]
            body = T.render(s, p["var"], p["lit_v"], p["lit_o"], p["sig"])
            lead = f"回头说第{days[i]}日" if days[i] < maxday else f"第{days[i]}日"
            maxday = max(maxday, days[i])
            sents.append(f"{lead}，{body}。")
        cast = "人物：" + "、".join(names) + "。"
        story = T.PREAMBLE + "\n" + cast + "\n" + "\n".join(sents)
        out.append(dict(story=story, sentences=sents, order=order, days=days, params=params))
    q = f"到第{days[-1]}日为止，" + "".join(f"{c}以为" for c in Q) + "碰头的地方是哪儿？"
    return out, q


def options_for(rng, seqA, gA, gB):
    """选项 = 文中提到过的全部地名（每个选项都在文中出现过，字面或别称）。"""
    lit = []
    for s in seqA:
        for x in (s.get("v"), s.get("orig")):
            if x and x not in lit:
                lit.append(x)
    opts = list(dict.fromkeys([gA, gB] + lit))
    rng.shuffle(opts)
    return opts


def gen_one(seed, skel, n, split, max_tries=2000):
    rng = random.Random(seed)
    fails = {}
    for t in range(1, max_tries + 1):
        res, why = build_pair(rng, skel, n)
        if res is None:
            fails[why] = fails.get(why, 0) + 1
            continue
        seqA, seqB, meta = res
        Q = meta["Q"]
        dA, okA = interlock(seqA, Q, n)
        if not okA:
            key = "A:" + ",".join(k for k, v in dA["ok"].items() if not v)
            fails[key] = fails.get(key, 0) + 1
            continue
        dB, okB = interlock(seqB, Q, n)
        if not okB:
            key = "B:" + ",".join(k for k, v in dB["ok"].items() if not v)
            fails[key] = fails.get(key, 0) + 1
            continue
        if dA["gold"] == dB["gold"]:
            fails["same"] = fails.get("same", 0) + 1
            continue
        texts, q = render_pair(rng, seqA, seqB, Q, meta["names"])
        opts = options_for(rng, seqA, dA["gold"], dB["gold"])
        rec = dict(pair_id=f"il-{split}-{skel}-n{n}-{seed}", family=seed, version=VERSION, split=split, skel=skel,
                   n=n, dom="place", tries=t, fails=fails, chain=Q, meta=meta)
        for tag, seq, d, tx in (("A", seqA, dA, texts[0]), ("B", seqB, dB, texts[1])):
            rec[tag] = dict(story=tx["story"], sentences=tx["sentences"], order=tx["order"], days=tx["days"],
                            params=tx["params"], question=q, options=opts, gold=d["gold"], specs=seq,
                            **{k: d[k] for k in ("r", "strong", "prefix_ok", "layers", "supports", "suffix_vals",
                                                 "trace", "trace_paths", "trace_kinds", "N", "k_min")})
        return rec
    return dict(pair_id=f"il-{split}-{skel}-n{n}-{seed}", family=seed, split=split, skel=skel, n=n,
                failed=True, fails=fails)


def seeds_for(split, cell_idx, per):
    base = SEED_BASE[split] + cell_idx * 10_000
    return [base + i for i in range(per)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, choices=list(SEED_BASE))
    ap.add_argument("--per", type=int, default=40)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cells", default="all")
    a = ap.parse_args()
    cells = CELLS if a.cells == "all" else [c for c in CELLS if f"{c[0]}n{c[1]}" in a.cells.split(",")]
    n_ok = n_fail = 0
    with open(a.out, "w") as f:
        for ci, (skel, n) in enumerate(CELLS):
            if (skel, n) not in cells:
                continue
            for sd in seeds_for(a.split, ci, a.per):
                rec = gen_one(sd, skel, n, a.split)
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                if rec.get("failed"):
                    n_fail += 1
                else:
                    n_ok += 1
            print(f"{skel} n={n}: done", flush=True)
    print(f"ok={n_ok} failed={n_fail} → {a.out}")


if __name__ == "__main__":
    main()
