"""exp015 · 叙事骨架高阶题生成器（8 骨架 × 3/4 阶，成对题）。

核心设计（预登记 docs/experiments/exp015-narrative-skeleton-gen/readme.md）：
- 每对 = A、B 两版；两版只差**一句里两个人名对调**（装置事件里两人角色互换），其余逐字相同，金标不同。
  对调由自动搜索给出：在骨架构造器的角色槽位上穷举人选，找「A 支持整条问句链、对调两人后不再支持（或走到另一个值）」的组合。
- 强组：Ln ≠ 现实、全部前缀、全部后缀；前缀组：只要求 Ln ≠ 现实与前缀，且 Ln 等于某个后缀值（两版都是）。
- G3 组：装置只在 L(n−1)（问句链去掉末人）上起作用，Ln 由之后的「当众说起某人的行为」给出；对调发生在后一句「当众说起」里。
- 低层由「设置句」覆盖：现实（私下改动）、L1（悄悄告诉）、L2+（透底：行为显露）；后缀同理。
- 文本：每句句首写事件日；允许倒叙（「回头说第k日，」）；在场干扰人；同类诱饵装置放在顶层装置之前。

用法：
  uv run python gen.py --selftest
  uv run python gen.py --version v1 --split dev --n-pairs 20 --out v1/dev.jsonl
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "delcheck"))
sys.path.insert(0, str(HERE))

from delcheck import check, belief  # noqa: E402
import narrgen_ext as NX  # noqa: E402
import behavior_templates as BT  # noqa: E402

SKELS = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]
SKEL_NAME = {"S1": "设计偷听", "S2": "拆信换信", "S3": "装不知道", "S4": "离间", "S5": "反间传递",
             "S6": "错认受话人", "S7": "撞破秘密", "S8": "诈知"}
SKEL_CTOR = {"S1": "staged2", "S2": "letter2", "S3": "pretend", "S4": "smear", "S5": "intel",
             "S6": "misaddr2", "S7": "caught", "S8": "bluff"}
INIT = "（无）"
SEED_BASE = {"pilot": 9_000_000, "v1": 100_000, "v2": 200_000, "v3": 300_000}
VAL_OFFSET = 1_000_000
P_PREFIX, P_G3 = 0.3, 0.3
NEST_RE = re.compile("|".join(BT.BELIEF_VERBS))


# ───────────────────────── 装置角色槽位穷举 ─────────────────────────
def _rest(P, used):
    return [x for x in P if x not in used]


def _subs(P, used, lo, hi):
    R = _rest(P, used)
    for k in range(lo, hi + 1):
        for c in itertools.combinations(R, k):
            yield list(c)


def enum_roles(skel, P):
    """在人选池 P 上穷举骨架装置的角色分配（不含取值）。"""
    perm = itertools.permutations
    if skel == "S1":
        for sp, pa, ea in perm(P, 3):
            for tip in _subs(P, (sp, pa, ea), 0, 1):
                yield dict(speaker=sp, partners=[pa], eaves=ea, tipsters=tip)
    elif skel == "S2":
        for w, r, c in perm(P, 3):
            for acc in _subs(P, (w, r, c), 0, 1):
                yield dict(writer=w, reader=r, courier=c, accomplices=acc)
    elif skel == "S3":
        for sp in P:
            for hs in _subs(P, (sp,), 1, 2):
                for ws in _subs(P, [sp, *hs], 0, 2):
                    yield dict(speaker=sp, hearers=hs, witnesses=ws)
    elif skel == "S4":
        for sp, p, q in perm(P, 3):
            for hs in _subs(P, (sp, p, q), 1, 1):
                for ws in _subs(P, [sp, p, q, *hs], 0, 1):
                    yield dict(speaker=sp, hearers=hs, p=p, q=q, witnesses=ws)
    elif skel == "S5":
        for sp, h in perm(P, 2):
            for ev in _subs(P, (sp, h), 1, 2):
                yield dict(speaker=sp, hearers=[h], eaves=ev)
    elif skel == "S6":
        for sp, it, hr in perm(P, 3):
            for ws in _subs(P, (sp, it, hr), 0, 1):
                yield dict(speaker=sp, intended=it, hearer=hr, witnesses=ws)
    elif skel == "S7":
        for c, o in perm(P, 2):
            for ev in _subs(P, (c, o), 0, 2):
                yield dict(catcher=c, owner=o, eaves=ev)
    elif skel == "S8":
        for sp in P:
            for hs in _subs(P, (sp,), 1, 3):
                yield dict(speaker=sp, hearers=hs)


def with_vals(skel, kw, v, v2=None):
    kw = dict(kw, name="")
    if skel == "S2":
        kw["orig"], kw["fake"] = v, v2
    else:
        kw["v"] = v
    return kw


def names_in(kw):
    out = []
    for k, x in kw.items():
        if k in ("v", "orig", "fake", "name"):
            continue
        for y in ([x] if isinstance(x, str) else x):
            out.append(y)
    return out


def swap_kw(kw, a, b):
    def sw(y):
        return b if y == a else a if y == b else y
    out = {}
    for k, x in kw.items():
        if k in ("v", "orig", "fake", "name"):
            out[k] = x
        elif isinstance(x, str):
            out[k] = sw(x)
        else:
            out[k] = [sw(y) for y in x]
    return out


def reach(ctor, kw, path):
    ev = NX.build({"ctor": ctor, "kw": kw})
    p = ev.actual
    for a in path:
        p = ev.step(p, a)
    return ev.points[p].get("X")


_CACHE = {}


def device_table(skel, k):
    """抽象人名：链 C0..C(k-1)、旁人 B0 B1。返回 (支持列表, 不支持列表, 对调候选[(α, x, y)])。"""
    key = (skel, k)
    if key in _CACHE:
        return _CACHE[key]
    chain = [f"C{i}" for i in range(k)]
    P = chain + ["B0", "B1"]
    ctor = SKEL_CTOR[skel]
    sup, blk, cand = [], [], []
    for kw in enum_roles(skel, P):
        kv = with_vals(skel, kw, "V", "W")
        ra = reach(ctor, kv, chain)
        (sup if ra is not None else blk).append(kw)
        if ra is None:
            continue
        ns = names_in(kw)
        for x, y in itertools.combinations(ns, 2):
            kb = swap_kw(kv, x, y)
            if reach(ctor, kb, chain) != ra:
                cand.append((kw, x, y))
    _CACHE[key] = (sup, blk, cand)
    return _CACHE[key]


def mapkw(kw, M):
    out = {}
    for k, x in kw.items():
        out[k] = M.get(x, x) if isinstance(x, str) else [M.get(y, y) for y in x]
    return out


# ───────────────────────── 组装一对 ─────────────────────────
class Fail(Exception):
    pass


def spec(ctor, kw, tpl=None, t=0, extra=None):
    return {"ctor": ctor, "kw": kw, "tpl": tpl or ctor, "t": t, "extra": extra or {}}


def build_events(specs):
    evs = []
    for i, s in enumerate(specs):
        e = NX.build(s)
        e.name = f"e{i}"
        evs.append(e)
    return evs


def render_sentence(s, D):
    kw = dict(s["kw"], **s["extra"])
    return BT.render(s["tpl"], kw, D, s["t"])


def nest_hits(text):
    return len(NEST_RE.findall(text))


def evaluate(specs, chain):
    evs = build_events(specs)
    res = check("", INIT, evs, chain, show=False)
    n = len(chain)
    res["gold"] = res["pref"][n][0]
    res["sups"] = [s for _, s in res["pref"]]
    res["suffix_vals"] = [v for v, _ in res["suff"]]
    # 跳层（预登记 G-b 点名规则）：链上去掉第 j 人（j = 2..n-1；去首人 = 后缀，去末人 = 前缀 n-1，已另管）
    res["drop_vals"] = [belief(INIT, evs, chain[:j] + chain[j + 1:])[0] for j in range(1, n - 1)]
    return res


def _try_pair(skel, n, dom, rng, prefix_group, g3):
    D = BT.DOMAINS[dom]
    pool = rng.choice([BT.TIANGAN, BT.CNAMES])
    people = rng.sample(pool, n + 6)
    chain, byst, oth = people[:n], people[n:n + 2], people[n + 2:]
    vals = rng.sample(D["pool"], len(D["pool"]))
    vi = iter(vals)
    used = [0]

    def nv():
        used[0] += 1
        try:
            return next(vi)
        except StopIteration:
            raise Fail("values")

    def spare(k):
        """顶层诱饵之后还要留给设置句的值：现实 1 + L1..L(n-1) + 后缀 n-1 + 跳层 n-2。"""
        return len(vals) - used[0] - (3 * n - 3) >= k

    def place(top, extra):
        """同类诱饵随机插进顶层块（不改变 D1→D2 等既有相对次序）。v1 试跑 p3 后加：
        随机猜两个装置值的成对基线约 .25，10–20 对下常被噪声推过 .40；多放同类挡住句把基线压到约 1/9。"""
        for tag, sp_ in extra:
            top.insert(rng.randint(0, len(top)), (tag, sp_))
        return top
    ctor = SKEL_CTOR[skel]
    tt = lambda: rng.randrange(1 << 16)  # noqa: E731

    body = []        # (spec, tag)，tag 用于位置约束
    p0 = nv()
    init = spec("tell", dict(name="", group=list(people), v=p0), tpl="tell_public", t=tt())

    if not g3:
        sup, blk, cand = device_table(skel, n)
        if not cand:
            raise Fail("no-cand")
        M = {f"C{i}": c for i, c in enumerate(chain)} | {"B0": byst[0], "B1": byst[1]}
        kwA, x, y = rng.choice(cand)
        u1, u2, v1, v2 = nv(), nv(), nv(), nv()
        kwB_abs = swap_kw(kwA, x, y)
        sup_d1 = [k for k in sup if k != kwA and k != kwB_abs]   # 诱饵与顶层 A/B 两版的角色分配都不同
        if not sup_d1:
            raise Fail("no-decoy")
        d1kw = mapkw(rng.choice(sup_d1), M)
        D1 = spec(ctor, with_vals(skel, d1kw, u1, u2), t=tt())
        kwA = mapkw(kwA, M)
        sx, sy = M[x], M[y]
        D2A = spec(ctor, with_vals(skel, kwA, v1, v2), t=tt())
        top = [("D1", D1), ("D2", D2A)]
        extra = []
        for tag, prob in (("D0", 1.0), ("D0b", 0.5)):
            if blk and rng.random() < prob and spare(2):
                pat = kwB_abs if (kwB_abs in blk and rng.random() < 0.5) else rng.choice(blk)
                extra.append((tag, spec(ctor, with_vals(skel, mapkw(pat, M), nv(), nv()), t=tt())))
        top = place(top, extra)
        dev_val = None
    else:
        sup, blk, _ = device_table(skel, n - 1)
        if not sup:
            raise Fail("no-g3-device")
        M = {f"C{i}": c for i, c in enumerate(chain[:n - 1])} | {"B0": byst[0], "B1": byst[1]}
        dv, dv2 = nv(), nv()
        DG = spec(ctor, with_vals(skel, mapkw(rng.choice(sup), M), dv, dv2), t=tt())
        hs = chain[:n - 1] + [byst[0]]
        rng.shuffle(hs)
        w1, w2 = nv(), nv()
        sp1, sp2 = rng.sample(oth, 2)
        R1 = spec("group_report", dict(name="", speaker=sp1, hearers=list(hs), about=[chain[-1]], v=w1), t=tt())
        R2A = spec("group_report", dict(name="", speaker=sp2, hearers=list(hs), about=[chain[-1]], v=w2), t=tt())
        sx, sy = chain[-1], byst[0]
        top = [("DG", DG), ("D1", R1), ("D2", R2A)]
        extra = []
        if blk and rng.random() < 0.5 and spare(3):
            extra.append(("D0", spec(ctor, with_vals(skel, mapkw(rng.choice(blk), M), nv(), nv()), t=tt())))
        # 同类挡住句：讲的是旁人、c_n 在听者里（= B 版顶层的排列），A 版里也有这种形
        for tag, prob in (("R0", 1.0), ("R0b", 0.5)):
            if rng.random() < prob and spare(1):
                hs0 = chain[:n - 1] + [chain[-1]]
                rng.shuffle(hs0)
                extra.append((tag, spec("group_report", dict(name="", speaker=rng.choice(oth), hearers=hs0,
                                                             about=[byst[0]], v=nv()), t=tt())))
        # 分头私下讲 c_n 的挡住句（人名集合与 R2 相同）：试跑 p6 后加——「最晚一句讲 c_n、其余链上人全在场」
        # 在 G3 题上仍 .57；分头私下说不构成互知，挡住高阶，只有读懂「当众 / 分头」才分得开
        for tag, prob in (("Rs", 1.0), ("Rsb", 0.5)):
            if rng.random() < prob and spare(1):
                hs0 = chain[:n - 1] + [byst[0]]
                rng.shuffle(hs0)
                extra.append((tag, spec("sep_report", dict(name="", speaker=rng.choice(oth), hearers=hs0,
                                                           about=[chain[-1]], v=nv()), t=tt())))
        # 讲 c_n 的挡住句：听者缺一个链上人（拿旁人补齐，人数不变）——试跑 p5 后加：
        # G3 题「最晚一句讲 c_n 的 group_report」几乎就是答案（G-c G3 题 .63）
        for tag, prob in (("Rc", 1.0), ("Rcb", 0.5)):
            if rng.random() < prob and spare(1):
                miss = rng.randrange(n - 1)
                hs0 = [c for k, c in enumerate(chain[:n - 1]) if k != miss] + list(byst)
                rng.shuffle(hs0)
                extra.append((tag, spec("group_report", dict(name="", speaker=rng.choice(oth), hearers=hs0,
                                                             about=[chain[-1]], v=nv()), t=tt())))
        top = place(top, extra)
        dev_val = None

    # 设置句：现实、L1..L(n-1)（G3：到 L(n-2)），后缀
    setters = []
    setters.append(spec("ont", dict(name="", group=rng.sample(oth, 2), v=nv()), t=tt()))
    top_layer = n - 1 if not g3 else n - 2
    for k in range(1, top_layer + 1):
        sp = rng.choice(oth + byst)
        if k == 1:
            setters.append(spec("relay", dict(name="", speaker=sp, hearers=[chain[0]], v=nv()), t=tt()))
        else:
            setters.append(spec("report", dict(name="", speaker=sp, hearers=[chain[0]], about=chain[1:k], v=nv()), t=tt()))
    suff_specs = []
    for j in range(1, n):
        sp = rng.choice(oth)
        sub = chain[j:]
        if len(sub) == 1:
            suff_specs.append((j, spec("relay", dict(name="", speaker=sp, hearers=[sub[0]], v=nv()), t=tt())))
        else:
            suff_specs.append((j, spec("report", dict(name="", speaker=sp, hearers=[sub[0]], about=sub[1:], v=nv()), t=tt())))
    # 跳层设置句（v1 试跑后加）：给每条跳层路径 c1→…（跳过 c_j）→c_n 一个在顶层之后的独立值，
    # 否则顶层装置同时支持跳层路径，「跳层」规则直接答对（试跑 pilot 多格 > .40）
    for j in range(1, n - 1):
        path = chain[:j] + chain[j + 1:]
        setters.append(spec("report", dict(name="", speaker=rng.choice(oth + byst), hearers=[path[0]], about=path[1:],
                                           v=nv()), t=tt()))
    # 干扰：链外人之间互传；末尾嚼舌头（点名全部链上人物）
    distract = []
    for _ in range(rng.randint(1, 2)):
        a, b = rng.sample(oth + byst, 2)
        distract.append(spec("relay", dict(name="", speaker=a, hearers=[b], v=rng.choice(vals[:2 * n + 4])), t=tt()))
    gossip = None
    if rng.random() < 0.7:
        a, b = rng.sample(oth, 2)
        named = list(chain)
        rng.shuffle(named)
        gossip = spec("report", dict(name="", speaker=a, hearers=[b], about=[rng.choice(chain)],
                                     v=rng.choice(vals[:2 * n + 4])), tpl="gossip", t=tt(), extra=dict(named=named))

    skip_orders = list(range(1, n))
    rng.shuffle(skip_orders)
    skip_choices = skip_orders if prefix_group else [None]
    for skip in skip_choices:
        for _ in range(12):
            # 时间线：init 在最前；顶层装置块保持相对次序；设置句一半概率全在其后，一半随机插入
            mids = [s for _, s in top]
            rest = setters + [s for j, s in suff_specs if j != skip] + distract
            rng.shuffle(rest)
            seq = list(mids)
            after = rng.random() < 0.5
            for s in rest:
                lo = len(mids) if after else 1
                pos = rng.randint(min(lo, len(seq)), len(seq))
                # 保证插入后顶层块相对次序不变（插入不改变相对次序）
                seq.insert(pos, s)
            if gossip is not None:
                seq.insert(rng.randint(max(0, len(seq) - 2), len(seq)), gossip)
            seqA = [init] + seq
            i2 = next(i for i, s in enumerate(seqA) if s is dict(top)["D2"])
            seqB = list(seqA)
            seqB[i2] = dict(seqA[i2], kw=swap_kw(seqA[i2]["kw"], sx, sy))
            ra, rb = evaluate(seqA, chain), evaluate(seqB, chain)
            if not (ra["r"] == n and rb["r"] == n and ra["gold"] != rb["gold"]):
                continue
            if ra["sups"][n] != f"e{i2}":
                continue
            if ra["gold"] in ra["drop_vals"] or rb["gold"] in rb["drop_vals"]:
                continue
            if prefix_group:
                if not (ra["prefix_ok"] and rb["prefix_ok"] and not ra["strong"] and not rb["strong"]):
                    continue
            else:
                if not (ra["strong"] and rb["strong"]):
                    continue
            if g3:
                ig = next(i for i, s in enumerate(seqA) if s is dict(top)["DG"])
                if not (ra["sups"][n - 1] == f"e{ig}" and rb["sups"][n - 1] == f"e{ig}"):
                    continue
            return dict(chain=chain, people=people, dom=dom, A=seqA, B=seqB, i2=i2, swap=[sx, sy],
                        resA=ra, resB=rb, skip=skip)
    raise Fail("constraints")


def render_item(core, rng):
    """把两版事件序列渲染成文本（两版共用日子、倒叙与选项次序）。"""
    D = BT.DOMAINS[core["dom"]]
    m = len(core["A"])
    days, d = [], 0
    for _ in range(m):
        d += rng.choice([1, 1, 2])
        days.append(d)
    order = list(range(m))
    nflash = rng.choice([0, 1, 1, 2])
    flash = set()
    for _ in range(nflash):
        cands = [i for i in order[1:-1] if i not in flash]
        if not cands:
            break
        f = rng.choice(cands)
        p = order.index(f)
        order.remove(f)
        order.insert(rng.randint(p + 1, len(order)), f)   # 往后挪：文本次序晚于事件次序
        flash.add(f)
    allv = []
    for s in core["A"]:
        for k in ("v", "orig", "fake"):
            if k in s["kw"] and s["kw"][k] not in allv:
                allv.append(s["kw"][k])
    opts = list(allv)
    rng.shuffle(opts)
    chain = core["chain"]
    q = f"到第{days[-1]}日为止，" + "".join(f"{c}以为" for c in chain) + D["ask"] + "？"
    out = {}
    for ver in ("A", "B"):
        sents = []
        for i in order:
            body = render_sentence(core[ver][i], D)
            head = f"回头说第{days[i]}日，" if i in flash else f"第{days[i]}日，"
            sents.append(head + body + "。")
        story = "".join(BT.PREAMBLE) + "\n人物：" + "、".join(core["people"]) + "。\n" + "\n".join(sents)
        res = core["res" + ver]
        out[ver] = dict(story=story, sentences=sents, question=q, options=opts, gold=res["gold"],
                        r=res["r"], strong=res["strong"], prefix_ok=res["prefix_ok"],
                        layers=[v for v, _ in res["pref"]], supports=res["sups"], suffix_vals=res["suffix_vals"],
                        specs=core[ver])
    out["meta"] = dict(days=days, order=order, flash=sorted(flash), i2=core["i2"], swap=core["swap"],
                       text_index_of_swap=order.index(core["i2"]))
    return out


def make_pair(version, split, skel, n, idx, seed, prefix_group, g3, max_tries=400):
    rng = random.Random(f"{version}|{skel}|{n}|{seed}")
    dom = rng.choice(list(BT.DOMAINS))
    last = None
    for t in range(max_tries):
        try:
            core = _try_pair(skel, n, dom, rng, prefix_group, g3)
        except Fail as e:
            last = str(e)
            continue
        item = render_item(core, rng)
        hits = sum(nest_hits(s) >= 2 for ver in "AB" for s in item[ver]["sentences"])
        if hits:
            last = "nest"
            continue
        item.update(pair_id=f"{version}-{split}-{skel}-{n}-{seed}", family=seed, version=version, split=split,
                    skel=skel, n=n, dom=dom, group="prefix" if prefix_group else "strong", g3=g3, tries=t + 1,
                    chain=core["chain"])
        return item
    return dict(fail=last, seed=seed)


def gen_cell(version, split, skel, n, n_pairs, time_limit=1800, extra=0):
    cell = SKELS.index(skel) * 2 + (n - 3)
    base = SEED_BASE[version] + cell * 10_000 + (VAL_OFFSET if split == "val" else 0)
    frng = random.Random(f"flags|{version}|{split}|{skel}|{n}")
    k_pref, k_g3 = round(P_PREFIX * n_pairs), round(P_G3 * n_pairs)
    fp = [True] * k_pref + [False] * (n_pairs - k_pref)
    fg = [True] * k_g3 + [False] * (n_pairs - k_g3)
    frng.shuffle(fp)
    frng.shuffle(fg)
    t0 = time.time()
    items, fails, seed, fallback = [], [], base, []
    g3_ok = bool(device_table(skel, n - 1)[0])   # 例：S4 离间至少三层链，2 阶装置不存在 → 该格不出 G3
    if not g3_ok:
        fg = [False] * n_pairs
    # 非 G3 需要另一个「支持」分配作同类诱饵（与顶层 A/B 两版分配都不同）；n 阶支持分配只有 1 个的格（S6-4、S8-4）
    # 出不了非 G3 题 → 全格走 G3，记入日志（偏离「约 30% G3」，在报告里写明）
    nong3_ok = len(device_table(skel, n)[0]) >= 2
    if not nong3_ok and g3_ok:
        fg = [True] * n_pairs
        fallback.append(dict(at=0, note="non-G3 无诱饵分配：全格 G3"))
    for i in range(n_pairs):
        while time.time() - t0 < time_limit:
            it = make_pair(version, split, skel, n, i, seed, fp[i], fg[i])
            seed += 1
            if "fail" in it:
                fails.append(dict(seed=it["seed"], why=it["fail"], prefix=fp[i], g3=fg[i]))
                if len([f for f in fails if f["prefix"] == fp[i] and f["g3"] == fg[i]]) > 25:
                    # 该组合在本格结构上出不来（如 S4-3 前缀组）：本格余下同组合的题退回强组 / 非 G3，记入日志
                    fallback.append(dict(at=i, prefix=fp[i], g3=fg[i]))
                    for j in range(i, n_pairs):
                        if fp[j] == fallback[-1]["prefix"] and fg[j] == fallback[-1]["g3"]:
                            if fp[j]:
                                fp[j] = False
                            else:
                                fg[j] = False
                continue
            items.append(it)
            break
    return items, fails, round(time.time() - t0, 1), g3_ok, fallback


# ───────────────────────── selftest ─────────────────────────
def diff_is_swap(a, b, x, y):
    """b 是否恰为 a 中 x、y 两个名字对调。"""
    tok = "\0"
    sw = a.replace(x, tok).replace(y, x).replace(tok, y)
    return sw == b and a != b


def verify_item(it):
    """回放与一致性核查，返回问题列表（空 = 通过）。"""
    errs = []
    chain = it["chain"]
    n = len(chain)
    for ver in "AB":
        X = it[ver]
        res = evaluate(X["specs"], chain)
        if res["gold"] != X["gold"] or res["r"] != X["r"] or res["r"] != n:
            errs.append(f"{ver}: replay mismatch / r≠n")
        if X["gold"] not in X["options"]:
            errs.append(f"{ver}: gold not in options")
        if it["group"] == "strong" and not res["strong"]:
            errs.append(f"{ver}: strong criterion")
        if it["group"] == "prefix" and not (res["prefix_ok"] and X["gold"] in res["suffix_vals"]):
            errs.append(f"{ver}: prefix-group criterion")
        if it.get("version") not in ("pilot",) and X["gold"] in res["drop_vals"]:
            errs.append(f"{ver}: drop-layer equals gold")
        for s in X["sentences"]:
            if nest_hits(s) >= 2:
                errs.append(f"{ver}: literal nesting: {s}")
        for ln in X["story"].split("\n")[0].split("。"):
            if nest_hits(ln) >= 2:
                errs.append("preamble nesting")
    if it["A"]["gold"] == it["B"]["gold"]:
        errs.append("A/B same gold")
    sa, sb = it["A"]["sentences"], it["B"]["sentences"]
    diffs = [i for i in range(len(sa)) if sa[i] != sb[i]]
    j = it["meta"]["text_index_of_swap"]
    x, y = it["meta"]["swap"]
    if diffs != [j] or not diff_is_swap(sa[j], sb[j], x, y):
        errs.append(f"A/B differ beyond one-sentence swap: {diffs}")
    if it["A"]["options"] != it["B"]["options"] or it["A"]["question"] != it["B"]["question"]:
        errs.append("question/options differ")
    return errs


def selftest():
    import subprocess
    problems = []
    # 1) 模板撞字：模板正文、取值池里不得含任何人名池的名字（单字天干也不行）
    names = BT.TIANGAN + BT.CNAMES
    for txt in BT.template_texts():
        for nm in names:
            if nm in txt:
                problems.append(f"模板撞字 {nm}: {txt}")
    for dn, D in BT.DOMAINS.items():
        for v in D["pool"]:
            for nm in names:
                if nm in v:
                    problems.append(f"取值撞字 {nm}: {v}")
        for k in ("noun", "ask", "gossip"):
            for nm in names:
                if nm in D[k]:
                    problems.append(f"{dn}.{k} 撞字 {nm}")
    for ln in BT.PREAMBLE:
        if nest_hits(ln) >= 2:
            problems.append(f"前言字面嵌套: {ln}")
    # 2) delcheck 原例子与 S7/S8 例子回放（只读跑，结果对比入库的输出）
    dc = ROOT / "scripts" / "delcheck"
    out = subprocess.run([sys.executable, "examples_s78.py"], cwd=dc, capture_output=True, text=True).stdout
    if out.strip() != (dc / "examples_s78_out.txt").read_text().strip():
        problems.append("examples_s78 回放与入库输出不一致")
    if out.count("✓") != 4:
        problems.append("S7/S8 成对未全过")
    # 3) 每格各出 2 对（试跑种子段 selftest 专用），逐对回放核查
    n_items = 0
    for skel in SKELS:
        for n in (3, 4):
            for i, (pg, g3) in enumerate([(False, False), (True, True)]):
                it = make_pair("pilot", "selftest", skel, n, i, 8_000_000 + i, pg, g3)
                if "fail" in it:
                    it = make_pair("pilot", "selftest", skel, n, i, 8_000_100 + i, pg, g3)
                if "fail" in it:
                    print(f"  （selftest 注：{skel}-{n} prefix={pg} g3={g3} 出题失败：{it['fail']}）")
                    continue
                n_items += 1
                for e in verify_item(it):
                    problems.append(f"{it['pair_id']}: {e}")
    # 4) 落盘数据（若有）全量核查
    for f in sorted(HERE.glob("v*/*.jsonl")):
        for line in f.open():
            it = json.loads(line)
            for e in verify_item(it):
                problems.append(f"{f.name}:{it['pair_id']}: {e}")
            n_items += 1
    if problems:
        print("\n".join(problems[:50]))
        print(f"SELFTEST FAIL ({len(problems)} 处)")
        sys.exit(1)
    print(f"已核 {n_items} 对：回放一致、金标在选项内、两版金标不同、两版只差一句对调、字面嵌套 0 处")
    print("SELFTEST OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--version", default="pilot")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--n-pairs", type=int, default=20)
    ap.add_argument("--cells", default="all", help="如 S1-3,S7-4；默认全部 16 格")
    ap.add_argument("--time-limit", type=int, default=1800)
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    cells = [(s, n) for s in SKELS for n in (3, 4)] if a.cells == "all" else \
        [(c.split("-")[0], int(c.split("-")[1])) for c in a.cells.split(",")]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    log = []
    with out.open("w") as fh:
        for skel, n in cells:
            items, fails, secs, g3_ok, fallback = gen_cell(a.version, a.split, skel, n, a.n_pairs, a.time_limit)
            for it in items:
                fh.write(json.dumps(it, ensure_ascii=False) + "\n")
            log.append(dict(cell=f"{skel}-{n}", got=len(items), want=a.n_pairs, fails=len(fails),
                            fail_why={w: sum(f["why"] == w for f in fails) for w in {f["why"] for f in fails}},
                            prefix=sum(it["group"] == "prefix" for it in items), g3=sum(it["g3"] for it in items), g3_possible=g3_ok, fallback=fallback,
                            secs=secs))
            print(json.dumps(log[-1], ensure_ascii=False), flush=True)
    out.with_suffix(".log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
