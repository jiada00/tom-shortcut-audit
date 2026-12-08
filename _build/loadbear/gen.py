"""exp019 · 生成器：成对题（A/B 只差一句「指认内鬼」里两个人名对调）。

用法：python gen.py <split> [n_per_cell]     split ∈ smoke / pilot / dev / val
输出：out/<split>.jsonl，每行一对：{pair_id, qtype, k, seed, A:{story,question,options,gold}, B:{…}, meta}
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sem as S  # noqa: E402
import tpl as T  # noqa: E402

CELLS = [(q, k) for q in ("next", "why") for k in (2, 3, 4)]
BASE = {"smoke": 7_900_000, "pilot": 7_000_000, "dev": 5_500_000, "val": 6_500_000, "dev1": 5_600_000, "val1": 6_600_000, "dev2": 5_700_000, "val2": 6_700_000}
GEN_VERSION = "v9"


def seed_of(split, ci, i):
    return BASE[split] + ci * 10_000 + i


# ───────────────────────── 打算森林 ─────────────────────────
def make_policies(rng, k, n_cast):
    cast = rng.sample(T.NAMES, n_cast)
    X = cast[0]
    chain = cast[1:k]            # c2..ck
    others = cast[k:]
    tgt = {X: None}
    tgt[chain[-1]] = None
    for j in range(len(chain) - 2, -1, -1):
        tgt[chain[j]] = chain[j + 1]
    assigned = list(chain)
    rng.shuffle(others)
    for p in others:
        if rng.random() < .3 or not assigned:
            tgt[p] = None
        else:
            tgt[p] = rng.choice(assigned)
        assigned.append(p)
    depth = {p: len(S.ppath(tgt, p)) for p in cast if p != X}
    return cast, X, chain, tgt, depth


# ───────────────────────── 事件（构造式） ─────────────────────────
# 思路：先搭一条承重链（每层一句、尾端一句告诉），在第 j 层放「早写 v / 晚写 w」两条竞争写入，
# 中间夹一句指认（成对句）：A 里它把晚写挡掉 → 金 = v；对调两名后不挡 → 金 = w。
# 再加诱饵：无效指认（太晚 / 被拒 / 被覆盖）、旁支链、旁观者、问到的人的低阶看法、链尾漂移。
# 所有性质最后由 check_next / why_search 用前向模拟逐条核验，不靠构造保证。
def ev_tell(s, h, v, t):
    return dict(kind="tell", s=s, h=h, v=v, _t=t)


def ev_see(o, a, t):
    return dict(kind="see", o=o, a=a, _t=t)


def ev_acc(s, h, z, t, tag=None):
    e = dict(kind="accuse", s=s, h=h, z=z, _t=t)
    if tag:
        e["_tag"] = tag
    return e


def plant(rng, cast, path, v, t0, t1):
    """在 [t0, t1] 里让 path 的值变成 v：尾端告诉一句，然后自下而上逐层看见。"""
    m = len(path)
    ts = sorted(rng.uniform(t0, t1) for _ in range(m))
    s = rng.choice([q for q in cast if q != path[-1]])
    out = [ev_tell(s, path[-1], v, ts[0])]
    for i in range(1, m):
        out.append(ev_see(path[m - 1 - i], path[m - i], ts[i]))
    return out


def noise(rng, cast, X, tgt, places, lo, hi, n_acc, focus=()):
    """旁支：其余人的短链、旁观者看见、诱饵指认（太晚 / 被拒 / 被覆盖 / 普通）。
    focus = 承重链上的 (听者, 被指认者) 对：六成诱饵指认落在这些对上，让「静态看门」的规则吃亏。"""
    ev = []
    others = [p for p in cast if p != X]
    for p in rng.sample(others, rng.randint(1, 3)):
        ev += plant(rng, cast, S.ppath(tgt, p), rng.choice(places), lo, hi)
    for _ in range(rng.randint(1, 3)):
        o, a = rng.sample(others, 2)
        ev.append(ev_see(o, a, rng.uniform(lo, hi)))
    for _ in range(n_acc):
        if focus and rng.random() < .6:
            h, z = rng.choice(focus)
        else:
            h = rng.choice(others)
            z = tgt.get(h) or rng.choice([q for q in cast if q != h])
        if z == h:
            continue
        kind = rng.choice(["late", "reject", "overwrite", "plain"])
        s = rng.choice([q for q in cast if q not in (h, z)])
        t = rng.uniform(lo, hi)
        if kind == "reject":
            s0 = rng.choice([q for q in cast if q not in (h, s)])
            ev.append(ev_acc(s0, h, s, t - .3))
            ev.append(ev_acc(s, h, z, t))
        elif kind == "overwrite":
            y = rng.choice([q for q in cast if q not in (h, z, s)])
            s2 = rng.choice([q for q in cast if q not in (h, z, y)])
            ev.append(ev_acc(s, h, z, t))
            ev.append(ev_acc(s2, h, y, t + .2))
        elif kind == "late":
            ev.append(ev_acc(s, h, z, hi + rng.uniform(0, .5)))
        else:
            ev.append(ev_acc(s, h, z, t))
    return ev


def gate_block(rng, cast, h, x, t0, t1):
    """在 (t0, t1) 里放「h 是否把 x 当内鬼」的成对机制（成对句带 gate 标记），三式等概率：
    甲 新指认：s 对 h 说 x 是内鬼；对调 h/z 后这话说给了 x，门不关。
    乙 覆盖解门：先有人对 h 说 x 是内鬼（门关），成对句 s 对 h 说 y 是内鬼（覆盖 → 门开）；对调后门仍关。
    丙 说话人被拒：成对句 s 对 h 说 q 是内鬼；随后 q 对 h 说 x 是内鬼——h 已疑 q，不理 → 门开；
       对调后 h 不疑 q，q 的话当真 → 门关。
    另有四成概率加一句「x 对 h 说 y' 是内鬼」（门关的那一版里 h 不理 x → 被拒；门开那一版照收，无害）。"""
    others = [q for q in cast if q not in (h, x)]
    ts = sorted(rng.uniform(t0, t1) for _ in range(3))
    form = rng.choice("甲乙丙")
    out = []
    if form == "甲":
        out.append(ev_acc(rng.choice(others), h, x, ts[1], "gate"))
    elif form == "乙":
        s0, s, y = rng.sample(others, 3)
        out.append(ev_acc(s0, h, x, ts[0]))
        out.append(ev_acc(s, h, y, ts[1], "gate"))
    else:
        s, q = rng.sample(others, 2)
        out.append(ev_acc(s, h, q, ts[0], "gate"))
        out.append(ev_acc(q, h, x, ts[1]))
    if rng.random() < .4:
        out.append(ev_acc(x, h, rng.choice(others), ts[2]))
    return out


def build_next(rng, cast, X, chain, tgt, places, k):
    path = (X,) + tuple(chain)          # 问句路径，长 k；a_i = path[i-1]
    a = lambda i: path[i - 1]
    j = rng.randint(1, k)               # 门所在的层：j<k 是 a_j 看 a_{j+1}；j=k 是 a_k 听告诉
    v, w, u, u2 = rng.sample(places, 4)
    ev = []
    for _ in range(rng.randint(1, 2)):  # 链尾早先听过、随即被覆盖的地名（让「按时间可支撑」的候选变多）
        ev.append(ev_tell(rng.choice([q for q in cast if q != a(k)]), a(k), rng.choice(places), rng.uniform(-1, -.01)))
    if j < k:
        h, x = a(j), a(j + 1)           # h 看 x：早一次读到 v，晚一次读到 w
        ev += plant(rng, cast, path[j:], v, 0, 2)
        ev.append(ev_see(h, x, 2.5))
        ev += plant(rng, cast, path[j:], w, 3, 5)
        ev.append(ev_see(h, x, 6))
    else:
        h = a(k)
        s1, x = rng.sample([q for q in cast if q != h], 2)   # x = 晚一次告诉的人
        ev.append(ev_tell(s1, h, v, 2.5))
        ev.append(ev_tell(x, h, w, 6))
    ev += gate_block(rng, cast, h, x, 2.6, 5.9)
    s = None
    ts = sorted(rng.uniform(6.5, 9) for _ in range(j - 1))
    for n, i in enumerate(range(j - 1, 0, -1)):
        ev.append(ev_see(a(i), a(i + 1), ts[n]))
    ev.append(ev_tell(rng.choice([q for q in cast if q != X]), X, u, rng.uniform(0, 10)))
    if 1 < j < k:   # 解门，好让链尾漂移传上去
        y = rng.choice([q for q in cast if q not in (a(j), a(j + 1))])
        sp = rng.choice([q for q in cast if q not in (a(j), a(j + 1), y)])
        ev.append(ev_acc(sp, a(j), y, 9.1))
    ev += plant(rng, cast, path[1:], u2, 9.2, 10)
    if k >= 3 and rng.random() < .5:
        ev.append(ev_see(X, a(3), rng.uniform(0, 10)))
    focus = [(path[i], path[i + 1]) for i in range(k - 1)]
    ev += noise(rng, cast, X, tgt, places, 0, 10, rng.randint(3, 6), focus)
    return ev


def fixed_block(rng, cast, h, x, t0, t1):
    """两版相同的「h 把 x 当内鬼」：新指认 / 先指别人再改指 x，各半。"""
    others = [q for q in cast if q not in (h, x)]
    ts = sorted(rng.uniform(t0, t1) for _ in range(2))
    if rng.random() < .5:
        return [ev_acc(rng.choice(others), h, x, ts[1])]
    s1, s2, y = rng.sample(others, 3)
    return [ev_acc(s1, h, y, ts[0]), ev_acc(s2, h, x, ts[1])]


def build_why(rng, cast, X, tgt, places, k, heads):
    T1, T2, T3 = heads
    P, r1, r2, q, u = rng.sample(places, 5)
    pp = lambda p: S.ppath(tgt, p)
    ev = []
    p3 = pp(T3)
    # 人人先有看法：一半先听过 P、随即被别的地名盖掉（静态支撑里人人都「通向过」P）
    for p in cast:
        if p == X or p in heads:
            continue
        if rng.random() < .5:
            ev += plant(rng, cast, pp(p), P, 0, 1.5)
        ev += plant(rng, cast, pp(p), rng.choice([x for x in places if x != P]), 1.5, 3)
    unlock3 = rng.random() < .5
    if unlock3:
        # 解锁诱饵：X 早先看到 T3 链是 P；随后有人对 X 说 T3 是内鬼、再改指 y（解锁）；T3 链改成 q，X 再看 →
        #   精确：读到 q（门已开）；静态门 / 先前存在门：当作被挡，留着旧的 P（骗静态门，不骗门盲）
        y3 = rng.choice([z for z in cast if z not in (X, T1, T2, T3)])
        ev += plant(rng, cast, p3, P, 0, 1.4)
        ev.append(ev_see(X, T3, 1.5))
        a1, a2 = rng.sample([z for z in cast if z not in (X, T3, y3)], 2)
        ev.append(ev_acc(a1, X, T3, 1.6))
        ev.append(ev_acc(a2, X, y3, 1.7))
        ev += plant(rng, cast, p3, q, 1.8, 3)
    else:
        ev += plant(rng, cast, p3, q, 0, 3)
    ev += plant(rng, cast, pp(T2), r2, 0, 3)
    if rng.random() < .5:
        ev += plant(rng, cast, pp(T1), r1, 0, 3)
        ev.append(ev_see(X, T1, rng.uniform(3.05, 3.4)))
    ev.append(ev_see(X, T3, rng.uniform(3.05, 3.4)))
    ev.append(ev_see(X, T2, rng.uniform(3.05, 3.4)))
    ev += plant(rng, cast, pp(T1), P, 3.5, 6)
    ev += plant(rng, cast, pp(T2), P, 3.5, 6)
    others = [q for q in cast if q not in (X, T1, T2)]
    other_heads = [h for h in heads if h not in (T1, T2)]
    form = rng.choices("甲乙丙", weights=[.2, .4, .4])[0]
    if form == "甲":
        # 甲式：T1 对 X 说 T2 是内鬼；对调说者与被指者 → X 改疑 T1
        safe = 6.0
        ev.append(ev_acc(T1, X, T2, rng.uniform(6.05, 6.6), "gate"))
    elif form == "乙":
        # 乙式：X 先已疑 T1；s 对 X 说 T2 是内鬼（覆盖，X 转而信 T1）；对调听者与被指者 → 这话说给了 T2，X 仍疑 T1
        pool = other_heads + others if rng.random() < .5 else others
        s = rng.choice(pool)
        s0 = rng.choice([q for q in others if q != s])
        safe = rng.uniform(2.0 if unlock3 else .5, 5.9)
        ev.append(ev_acc(s0, X, T1, safe))
        ev.append(ev_acc(s, X, T2, rng.uniform(6.05, 6.6), "gate"))
    else:
        # 丙式：s 对 X 说 q 是内鬼（成对句）；随后 q 对 X 说 T1 是内鬼；再后 T1 对 X 说 T2 是内鬼。
        #   A：X 疑 q → 不理 q → 信 T1 的话 → 疑 T2 → 金 = T1 链
        #   对调听者与被指者（这话说给了 q）：X 信 q → 疑 T1 → 不理 T1 的话 → 金 = T2 链
        s, q_ = rng.sample(others, 2)
        safe = 6.0
        ts = sorted(rng.uniform(6.05, 6.9) for _ in range(3))
        ev.append(ev_acc(s, X, q_, ts[0], "gate"))
        ev.append(ev_acc(q_, X, T1, ts[1]))
        ev.append(ev_acc(T1, X, T2, ts[2]))
    if rng.random() < .5:
        # 被拒的回嘴：T2 对 X 说 T1 是内鬼——X 已疑 T2 的那一版不理；另一版照收（X 本就疑 T1）
        ev.append(ev_acc(T2, X, T1, rng.uniform(6.95, 7.1)))
    # 早先的旧账：对 X 指认别的链头 / 任意人，都在成对机制之前，随后会被覆盖
    # 修订轮 1（v9）：旧账加到 2–4 句，说者 / 被指者多半取别的「堵人」者（诱饵链头），摊平「对 X 说过 / 被指过」的计数
    chasers = [p for p in cast if p not in (X, T1, T2) and tgt[p] is not None] or others
    for _ in range(rng.randint(2, 4)):
        z_ = rng.choice(chasers if rng.random() < .6 else other_heads + [T1, T2] + others)
        pool_s = [q for q in chasers if q != z_] if rng.random() < .6 else []
        s_ = rng.choice(pool_s or [q for q in cast if q not in (X, z_)])
        ev.append(ev_acc(s_, X, z_, rng.uniform(1.8 if unlock3 else 0, safe - .05)))
    # T3 链：门盲重放也读到 P，但 T3 那一层被门挡住（两版相同）；与解锁诱饵叠加 → 门盲与静态门都读到 P
    if len(p3) > 1:
        ev += plant(rng, cast, p3[1:], P, 3.5, 5.5)
        ev += fixed_block(rng, cast, T3, p3[1], 5.6, 5.9)
        ev.append(ev_see(T3, p3[1], 6.0))
    else:
        s3 = rng.choice([q for q in cast if q not in (T3, X)])
        ev += fixed_block(rng, cast, T3, s3, 5.6, 5.9)
        ev.append(ev_tell(s3, T3, P, 6.0))
    # 晚段：X 把除自己外的每个人都看一遍（金链头不再因「看得晚」而显眼）
    for p in cast:
        if p != X:
            ev.append(ev_see(X, p, rng.uniform(7.2, 8)))
    for p in cast:
        if p != X and p not in heads and rng.random() < .5:
            ev.append(ev_see(X, p, rng.uniform(0, 7)))
    ev += plant(rng, cast, pp(T3), P, 8.1, 10)      # 诱饵：T3 链也「有过」P，但在 X 看完之后
    # 修订轮 1（v9）：别的「堵人」者的链在 X 看完之后也多半改成 P——诱饵链头「实际以为」的也是 P（打 L-struct 的 is_actual / is_flat / is_shallow）
    for p in cast:
        if p not in (X, T1, T2, T3) and tgt[p] is not None and rng.random() < .7:
            ev += plant(rng, cast, pp(p), P, 8.1, 10)
    for p in cast:
        if p != X and tgt[p] is None and rng.random() < .5:
            ev.append(ev_tell(rng.choice([x for x in cast if x != p]), p, P, rng.uniform(8.1, 10)))
    ev.append(ev_tell(rng.choice([q for q in cast if q != X]), X, u, rng.uniform(0, 10)))
    # 对 X 的无效指认（太晚 / 太早被覆盖），说者与被指者取任意人（多半是别的链头）
    nonX = [q for q in cast if q != X]
    for _ in range(rng.randint(1, 3)):
        s_, z_ = rng.sample(nonX, 2)
        if rng.random() < .6:
            ev.append(ev_acc(s_, X, z_, rng.uniform(8.05, 10)))
        else:
            ev.append(ev_acc(s_, X, z_, rng.uniform(0, .25)))
    focus = []
    for h in heads:
        p = pp(h)
        focus += [(p[i], p[i + 1]) for i in range(len(p) - 1)]
    ev += noise(rng, cast, X, tgt, places, 0, 10, rng.randint(3, 6), focus)
    return ev


def order(ev):
    """按时间排序、去掉内部键；返回 (事件表, 成对句下标)。"""
    ev = sorted(ev, key=lambda e: e["_t"])
    pos = next(i for i, e in enumerate(ev) if e.get("_tag") == "gate")
    return [{x: y for x, y in e.items() if not x.startswith("_")} | dict(var=0) for e in ev], pos


def drop_bad(ev, tgt, pos):
    """反复删去「被看者此刻毫无打算」的 see（成对句不删），直到合法。"""
    while True:
        st = S.simulate(ev, tgt)
        if not st["bad"]:
            return ev, pos
        i = st["bad"][0]
        ev = ev[:i] + ev[i + 1:]
        if i < pos:
            pos -= 1


SWAPS = [("s", "h"), ("s", "z"), ("h", "z")]


def swapped(ev, i, sw):
    e = dict(ev[i])
    a, b = sw
    e[a], e[b] = e[b], e[a]
    return ev[:i] + [e] + ev[i + 1:]


# ───────────────────────── 检查 ─────────────────────────
def check_next(ev, tgt, X, chain, k):
    Q = (X,) + S.ppath(tgt, chain[0])
    assert len(Q) == k
    st = S.simulate(ev, tgt)
    if st["bad"]:
        return None
    g = st["B"].get(Q, S.INIT)
    if g == S.INIT:
        return None
    tr = S.trace(ev, tgt, Q)
    if None in tr or len(tr) != k:
        return None
    nec = S.layer_necessary(ev, tgt, Q, tr)
    if not all(nec):
        return None
    lower = {"X自己": st["B"].get((X,), S.INIT), "c2实际去处": st["B"].get(S.ppath(tgt, chain[0]), S.INIT)}
    if k >= 3:
        lower["跳层"] = st["B"].get((X,) + S.ppath(tgt, chain[1]), S.INIT)
    if g in lower.values():
        return None
    return dict(gold=g, Q=list(Q), trace=tr, lower=lower)


def gen_pair(split, qtype, k, seed, max_tries=600):
    rng = random.Random(seed)
    for tries in range(1, max_tries + 1):
        n_cast = rng.randint(8, 9) if qtype == "next" else rng.randint(9, 10)
        cast, X, chain, tgt, depth = make_policies(rng, k, n_cast)
        places = rng.sample(T.PLACES, rng.randint(6, 8))
        if qtype == "next":
            raw = build_next(rng, cast, X, chain, tgt, places, k)
        else:
            same_len = [p for p, d in depth.items() if d == k - 1]
            if len(same_len) < 3:
                continue
            raw = build_why(rng, cast, X, tgt, places, k, rng.sample(same_len, 3))
        ev0, pos = order(raw)
        evA, pos = drop_bad(ev0, tgt, pos)
        for e in evA:
            e["var"] = rng.randrange(3)
        sws = SWAPS[:]
        rng.shuffle(sws)
        flip = rng.random() < .5          # 随机决定哪一版叫 A
        if qtype == "next":
            a = check_next(evA, tgt, X, chain, k)
            if a is None:
                continue
            for sw in sws:
                evB = swapped(evA, pos, sw)
                b = check_next(evB, tgt, X, chain, k)
                if b is None or b["gold"] == a["gold"]:
                    continue
                if flip:
                    evA, evB, a, b = evB, evA, b, a
                return finish(split, qtype, k, seed, tries, rng, cast, X, chain, tgt, evA, evB, pos, sw, a, b, None)
        else:
            res = why_search(rng, evA, tgt, X, k, [(pos, sw) for sw in sws], flip)
            if res is None:
                continue
            evA2, evB, i, sw, info = res
            return finish(split, qtype, k, seed, tries, rng, cast, X, chain, tgt, evA2, evB, i, sw, None, None, info)
    return dict(pair_id=f"lb-{split}-{qtype}{k}-{seed}", qtype=qtype, k=k, seed=seed, failed=True, tries=max_tries)


def why_search(rng, ev, tgt, X, k, cand_swaps, flip=False):
    stA = S.simulate(ev, tgt)
    if stA["bad"]:
        return None
    chains = S.chain_paths(tgt, X, k)
    valA = {c: stA["B"].get(p, S.INIT) for c, p in chains.items()}
    for i, sw in cand_swaps:
        evB = swapped(ev, i, sw)
        stB = S.simulate(evB, tgt)
        if stB["bad"]:
            continue
        valB = {c: stB["B"].get(p, S.INIT) for c, p in chains.items()}
        kc = [c for c, p in chains.items() if len(p) == k]
        rng.shuffle(kc)
        for gA in kc:
            P = valA[gA]
            if P == S.INIT or valB[gA] == P:
                continue
            gBs = [c for c in kc if c != gA and valB[c] == P and valA[c] != P]
            if not gBs:
                continue
            gB = gBs[0]
            # 唯一真：其余选项在 A、B 都 ≠ P
            false_k = [c for c in kc if c not in (gA, gB) and valA[c] != P and valB[c] != P]
            false_low = [c for c, p in chains.items() if len(p) < k and valA[c] != P and valB[c] != P]
            n_low = min(1, len(false_low))
            if len(false_k) < 3 - n_low:
                continue
            # 每层必要（各在自己那一版）
            trA = S.trace(ev, tgt, chains[gA])
            trB = S.trace(evB, tgt, chains[gB])
            if None in trA or None in trB or len(trA) != k or len(trB) != k:
                continue
            if not all(S.layer_necessary(ev, tgt, chains[gA], trA)):
                continue
            if not all(S.layer_necessary(evB, tgt, chains[gB], trB)):
                continue
            opts = [gA, gB] + rng.sample(false_k, 3 - n_low) + rng.sample(false_low, n_low)
            rng.shuffle(opts)
            evA = ev
            if flip:
                evA, evB, gA, gB, trA, trB = evB, evA, gB, gA, trB, trA
            return evA, evB, i, sw, dict(P=P, gA=gA, gB=gB, opts=opts, chains={c: list(chains[c]) for c in opts},
                                         trA=trA, trB=trB)
    return None


def finish(split, qtype, k, seed, tries, rng, cast, X, chain, tgt, ev, evB, i, sw, a, b, info):
    n = len(ev)
    order = list(range(n))
    for j in range(n):
        if rng.random() < .2:
            x = order.index(j)
            if x < n - 1:
                order.pop(x)
                order.insert(rng.randint(x + 1, n - 1), j)
    cast_order = rng.sample(cast, len(cast))
    pol_order = rng.sample(cast, len(cast))
    last = n
    out = dict(pair_id=f"lb-{split}-{qtype}{k}-{seed}", qtype=qtype, k=k, seed=seed, tries=tries, gen=GEN_VERSION)
    if qtype == "next":
        places = []
        for e in ev:
            if e["kind"] == "tell" and e["v"] not in places:
                places.append(e["v"])
        opts = rng.sample(places, len(places))
        for tag, E, g in (("A", ev, a), ("B", evB, b)):
            out[tag] = dict(story=T.render_story(cast_order, tgt, X, E, order, pol_order),
                            question=T.q_next(X, chain[0], last), options=opts, gold=g["gold"])
        meta = dict(Q=a["Q"], traceA=a["trace"], traceB=b["trace"], lowerA=a["lower"], lowerB=b["lower"])
    else:
        P = info["P"]
        opts_txt = [T.why_option(info["chains"][c], P) for c in info["opts"]]
        for tag, E, g in (("A", ev, info["gA"]), ("B", evB, info["gB"])):
            out[tag] = dict(story=T.render_story(cast_order, tgt, X, E, order, pol_order),
                            question=T.q_why(X, P, last), options=opts_txt,
                            gold=opts_txt[info["opts"].index(g)])
        meta = dict(P=P, opt_keys=info["opts"], chains=info["chains"], traceA=info["trA"], traceB=info["trB"],
                    gA=info["gA"], gB=info["gB"])
    meta.update(X=X, chain=chain, tgt=tgt, swap_idx=i, swap=list(sw), events=ev, eventsB=evB, text_order=order)
    out["meta"] = meta
    return out


def main():
    split = sys.argv[1]
    npc = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    outd = HERE / "out"
    outd.mkdir(exist_ok=True)
    with open(outd / f"{split}.jsonl", "w") as f:
        for ci, (q, k) in enumerate(CELLS):
            # 依次取种子直到成功 npc 对，最多试 3×npc 个种子（评审① 7：why4 产出率低，补够 n）；失败的也写出、记数
            ok = i = 0
            while ok < npc and i < 3 * npc:
                r = gen_pair(split, q, k, seed_of(split, ci, i))
                ok += not r.get("failed")
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                i += 1
            print(f"{split} {q}{k}: {ok}/{i}", flush=True)


if __name__ == "__main__":
    main()
