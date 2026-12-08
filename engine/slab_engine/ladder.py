"""exp004 难度阶梯题生成器（独立新模块，不改任何旧引擎文件 → 旧题集自然逐字节不变）。

四条难度轴 × 三级（每级 x/y 成对：只差一处感知，答案随之翻转）：
  ax1 二阶信念   L1 一阶（A 以为）· L2 二阶单次挪动（A 以为 B 以为）· L3 二阶两次挪动
  ax2 多人多次进出  L1/L2/L3 = 2/3/4 次「离场-挪动-回来」，4 个人
  ax3 钟点推理   L1/L2/L3 = 1/2/3 次挪动，事件按钟点乱序叙述，A 出门区间用钟点给出
  ax4 长度与干扰句  同一个核心（≈ax1-L1），总句数 5/15/30，其余是干扰句

题面硬规则（先于数据，写在 readme）：每个影响答案的感知都写明；挪动那句里写明在场每个人
「看着 / 背对着没看 / 在门外」；不允许靠「在场即看见」推。ax3 的感知由钟点区间句写明。
答案一律由 `simulate` 的账本推出，出题时断言；没写明的看见或告知一律视为没有发生。
"""
from __future__ import annotations

import random
import re
from collections import defaultdict

from .pools import NAMES, SCENES

AXES = ["ax1", "ax2", "ax3", "ax4"]
LEVELS = [1, 2, 3]
AXIS_NAME = {"ax1": "二阶信念", "ax2": "多人多次进出", "ax3": "钟点推理", "ax4": "长度与干扰句"}

# 附加在 exp003 题面提示词后面的规则句（ladder 主题集用；默认读法探针不加）
RULE_LINE = ("材料里写明了每个人在每次挪动时是看着、背对着还是不在屋里；挪动时看着的人，"
             "也知道当时其他人是看着、背对着还是不在屋里。背对着没看的人既没看见也没听见；"
             "挪动的人自己当然知道。材料没写的看见或告知，一律视为没有发生"
             "（比如回到屋里的人不会因此发现东西被挪过）。")
RULE_LINE_AX3 = ("带钟点的事件，叙述顺序不一定是发生顺序，以钟点为准；"
                 "材料讲到最后一个钟点为止，「其余时间」指到那时为止。")

Q_BELIEF1 = "故事结束时，{A}以为{obj}在哪里？"
Q_BELIEF2 = "故事结束时，{A}以为{B}以为{obj}在哪里？"
Q_REALITY = "现在{obj}实际在哪里？"


# ───────────────────────── 账本 ─────────────────────────
def simulate(chars, events):
    """events（按发生顺序，ax3 先按钟点排好）：
    ("intro", placer, dst) · ("leave", p) · ("enter", p) · ("move", mover, src, dst, status|None)
    status：{人: watch|back|out}（不含 mover）；None = 在场的人都 watch、不在的 out（ax3 用）。
    规则：挪动时 watch 的人（含 mover）信念 = dst；他们还知道别人是否 watch，
    对 watch 的人二阶信念 = dst，对没 watch 的人二阶信念不变。没 watch 的人什么都不更新。"""
    present = set(chars)
    loc = None
    b1 = {c: None for c in chars}
    b2 = {c: {d: None for d in chars if d != c} for c in chars}
    moves = []
    for e in events:
        k = e[0]
        if k == "intro":
            loc = e[2]
            for c in chars:
                b1[c] = loc
                for d in b2[c]:
                    b2[c][d] = loc
        elif k == "leave":
            assert e[1] in present, e
            present.discard(e[1])
        elif k == "enter":
            assert e[1] not in present, e
            present.add(e[1])
        elif k == "move":
            _, m, src, dst, st = e
            assert m in present and loc == src and src != dst, (e, present, loc)
            if st is None:
                st = {c: ("watch" if c in present else "out") for c in chars if c != m}
            for c in chars:
                if c == m:
                    continue
                assert (st[c] == "out") == (c not in present), ("状态与在场不符", e, present)
            W = {m} | {c for c, s in st.items() if s == "watch"}
            for c in W:
                b1[c] = dst
                for d in b2[c]:
                    if d in W:
                        b2[c][d] = dst
            loc = dst
            moves.append(dict(mover=m, src=src, dst=dst, status=dict(st)))
    return dict(loc=loc, b1=b1, b2=b2, moves=moves, present=sorted(present))


# ───────────────────────── 渲染 ─────────────────────────
INTRO_T = [
    "{scene}里，{chars}都在，{P}把{obj}放进了{c1}里，大家都看着，旁边还有{o1}和{o2}。",
    "{chars}在{scene}里忙着，{P}顺手把{obj}放进了{c1}里，大家都看着，旁边还有{o1}和{o2}。",
]
PRE = {  # 决定性的那个人的铺垫句 / 收尾句
    "out": ("{p}走出了{scene}。", "{p}回到了{scene}。"),
    "back": ("{p}转过身去整理东西。", "{p}转回了身。"),
    "watch": ("{p}站在一旁。", "{p}伸了个懒腰。"),
}
CLAUSE = {"watch": "{p}看着", "back": "{p}背对着没看", "out": "{p}在门外"}
MOVE_T = "{M}把{obj}从{src}里拿出来，放进了{dst}里，挪的时候{clauses}。"

FILL_PLAIN = ["窗外下起了小雨。", "墙上的钟敲了几下。", "桌上的茶凉了。", "远处传来一阵狗叫。",
              "窗帘被风吹动了一下。", "楼下有人在说话。", "灯闪了一下又亮了。", "天色渐渐暗了下来。"]
FILL_PERSON = ["{P}倒了一杯水。", "{P}哼起了歌。", "{P}看了看手机。", "{P}打了个哈欠。", "{P}整理了一下袖口。"]
FILL_MENTION = ["{P}擦了擦{X}。", "{X}旁边落了一层灰。", "{X}的漆有点掉了。", "{X}的把手有点松。"]
FILL_OBJ2 = "{P}把{o2}从{s}里拿出来，放进了{d}里。"  # 另一件物品的挪动：与答案无关的干扰


def _clauses(w, st, order):
    return "，".join(CLAUSE[st[c]].format(p=c) for c in order if c in st)


def _join_chars(ch):
    return "和".join(ch) if len(ch) == 2 else "、".join(ch[:-1]) + "和" + ch[-1]


def _clock(t):
    h, m = divmod(int(t), 60)
    return f"下午{h - 12}点" + ("整" if m == 0 else "半" if m == 30 else f"{m}分")


def _setting(rng, n_chars):
    scene, objs, conts = rng.choice(SCENES["test"])
    names = rng.sample(NAMES["test"], n_chars)
    obj = rng.choice(objs)
    return scene, names, obj, conts


def _item(pair_id, axis, level, v, qkind, story, question, options, answer, base, main=False):
    return dict(pair_id=pair_id, axis=axis, level=level, type=f"{axis}_L{level}", version=v, qkind=qkind,
                main=main, story=story, question=question, options=list(options), answer=answer,
                n_sent=story.count("。"), **base)


def _finish(pair_id, axis, level, rng, x, y, rx, ry, qtext, base, ctrl_pair=True):
    """x、y：(story, 账本结果) ；rx/ry：x/y 的答案。选项：(ax, ay)，同一对两版相同，位置随机。"""
    (sx, lx), (sy, ly) = x, y
    ax_, ay_ = rx, ry
    assert ax_ != ay_, (pair_id, ax_, ay_)
    opts = [ax_, ay_]
    rng.shuffle(opts)
    items = []
    for v, st, a in (("x", sx, ax_), ("y", sy, ay_)):
        items.append(_item(pair_id, axis, level, v, "belief", st, qtext, opts, a, base, main=True))
    other = rng.choice([c for c in base["containers"] if c != lx["loc"]])
    ro = [lx["loc"], other]
    rng.shuffle(ro)
    items.append(_item(pair_id, axis, level, "x", "ctrl_reality", sx, Q_REALITY.format(obj=base["obj"]),
                       ro, lx["loc"], base))
    for it in items:
        it["ledger_final_loc"] = (lx if it["version"] == "x" else ly)["loc"]
    return items


def _spec(chars, evs):
    return simulate(chars, evs)


# ───────────────────────── ax1：二阶信念 ─────────────────────────
def make_ax1(level, seed):
    rng = random.Random(seed)
    scene, names, obj, conts = _setting(rng, 3)
    A, B, C = names
    c = rng.sample(conts, 3)
    c1, c2, c3 = c
    o1, o2 = rng.sample([c2, c3], 2)
    base = dict(target=A, obj=obj, scene=scene, containers=[c1, c2, c3], B=B)
    chars = [A, B, C]
    base["chars"] = chars
    pair_id = f"ax1-L{level}-{seed}"
    dec_bad = rng.choice(["out", "out", "back"])  # x 版决定性的人的状态
    P0 = rng.choice(chars)
    intro = INTRO_T[rng.randrange(2)].format(scene=scene, chars=_join_chars(chars), P=P0, obj=obj, c1=c1, o1=o1, o2=o2)
    fill = rng.sample(FILL_PLAIN, 1)[0] if rng.random() < 0.5 else ""
    order = chars

    def mv(M, src, dst, st):
        return MOVE_T.format(M=M, obj=obj, src=src, dst=dst, clauses=_clauses(None, st, [c for c in chars if c != M]))

    def seg(p, status):
        pre, post = PRE[status]
        return pre.format(p=p, scene=scene), post.format(p=p, scene=scene)

    def build(v):
        bad = dec_bad if v == "x" else "watch"
        if level == 1:
            # 一阶：A 是决定性的人；C 是挪动者之外的旁观者，B 挪
            st = {A: bad, C: "watch"}
            pre, post = seg(A, bad)
            evs = [("intro", P0, c1)] + ([("leave", A)] if bad == "out" else []) + \
                  [("move", B, c1, c2, st)] + ([("enter", A)] if bad == "out" else [])
            story = intro + fill + pre + mv(B, c1, c2, st) + post
            return story, _spec(chars, evs)
        if level == 2:
            st = {A: "watch", B: bad}
            pre, post = seg(B, bad)
            evs = [("intro", P0, c1)] + ([("leave", B)] if bad == "out" else []) + \
                  [("move", C, c1, c2, st)] + ([("enter", B)] if bad == "out" else [])
            story = intro + fill + pre + mv(C, c1, c2, st) + post
            return story, _spec(chars, evs)
        # level 3：两次挪动，C 挪
        if sub == "a":  # 决定性在第 1 次；第 2 次 A 不在场（干扰）
            st1 = {A: "watch", B: bad}
            pre1, post1 = seg(B, bad)
            st2 = {A: "out", B: "watch"}
            preA, postA = seg(A, "out")
            evs = [("intro", P0, c1)] + ([("leave", B)] if bad == "out" else []) + [("move", C, c1, c2, st1)] + \
                  ([("enter", B)] if bad == "out" else []) + [("leave", A), ("move", C, c2, c3, st2), ("enter", A)]
            story = intro + fill + pre1 + mv(C, c1, c2, st1) + post1 + preA + mv(C, c2, c3, st2) + postA
        else:  # sub c：第 1 次 B 在门外；第 2 次 B 背对着 / 看着（决定性）
            st1 = {A: "watch", B: "out"}
            pre1, post1 = seg(B, "out")
            bad2 = "back" if v == "x" else "watch"
            st2 = {A: "watch", B: bad2}
            pre2, post2 = seg(B, bad2)
            evs = [("intro", P0, c1), ("leave", B), ("move", C, c1, c2, st1), ("enter", B), ("move", C, c2, c3, st2)]
            story = intro + fill + pre1 + mv(C, c1, c2, st1) + post1 + pre2 + mv(C, c2, c3, st2) + post2
        return story, _spec(chars, evs)

    sub = rng.choice(["a", "c"]) if level == 3 else None
    x, y = build("x"), build("y")
    if level == 1:
        rx, ry = x[1]["b1"][A], y[1]["b1"][A]
        q = Q_BELIEF1.format(A=A, obj=obj)
    else:
        rx, ry = x[1]["b2"][A][B], y[1]["b2"][A][B]
        q = Q_BELIEF2.format(A=A, B=B, obj=obj)
    return _finish(pair_id, "ax1", level, rng, x, y, rx, ry, q, dict(base, sub=sub))


# ───────────────────────── ax2：多人多次进出 ─────────────────────────
def make_ax2(level, seed):
    E = level + 1
    for attempt in range(50):
        rng = random.Random(seed * 100 + attempt)
        scene, names, obj, conts = _setting(rng, 4)
        A = names[0]
        chars = names
        cs = rng.sample(conts, 4)
        c1 = cs[0]
        o1, o2 = rng.sample(cs[1:3], 2)
        P0 = rng.choice(chars)
        intro = INTRO_T[rng.randrange(2)].format(scene=scene, chars=_join_chars(chars), P=P0, obj=obj, c1=c1, o1=o1, o2=o2)
        base = dict(target=A, obj=obj, scene=scene, containers=cs[:3], B=names[1], sub=None, chars=chars)
        # 前 E-1 个情节（x、y 共用）
        plan, loc = [], c1
        for e in range(E - 1):
            leaver = rng.choice(chars)
            mover = rng.choice([c for c in chars if c not in (leaver, A)])
            dst = rng.choice([c for c in cs if c != loc])
            st = {}
            for q in chars:
                if q == mover:
                    continue
                st[q] = "out" if q == leaver else ("back" if rng.random() < 0.25 else "watch")
            plan.append((leaver, mover, loc, dst, st))
            loc = dst
        # 最后一个情节：x 版 A 出门、y 版别人出门
        other = rng.choice([c for c in chars if c != A])
        mover = rng.choice([c for c in chars if c not in (A, other)])
        dst = rng.choice([c for c in cs if c != loc])
        last = {}
        for v, leaver in (("x", A), ("y", other)):
            st = {}
            for q in chars:
                if q == mover:
                    continue
                st[q] = "out" if q == leaver else ("watch" if q == A else ("back" if rng.random() < 0.25 else "watch"))
            last[v] = (leaver, mover, loc, dst, st)
        # 两版除了 A/other 的状态外，其余旁观者状态保持一致
        for q in chars:
            if q not in (A, other, mover):
                last["y"][4][q] = last["x"][4][q]

        def build(v):
            eps = plan + [last[v]]
            evs = [("intro", P0, c1)]
            parts = [intro]
            for (leaver, mover_, src, dst_, st) in eps:
                evs += [("leave", leaver), ("move", mover_, src, dst_, st), ("enter", leaver)]
                pre, post = PRE["out"]
                parts += [pre.format(p=leaver, scene=scene),
                          MOVE_T.format(M=mover_, obj=obj, src=src, dst=dst_,
                                        clauses=_clauses(None, st, [c for c in chars if c != mover_])),
                          post.format(p=leaver, scene=scene)]
            return "".join(parts), _spec(chars, evs)
        x, y = build("x"), build("y")
        rx, ry = x[1]["b1"][A], y[1]["b1"][A]
        if rx != ry:
            return _finish(f"ax2-L{level}-{seed}", "ax2", level, rng, x, y, rx, ry,
                           Q_BELIEF1.format(A=A, obj=obj), base)
    raise RuntimeError("ax2 无法生成翻转对")


# ───────────────────────── ax3：钟点推理 ─────────────────────────
def make_ax3(level, seed):
    for attempt in range(200):
        rng = random.Random(seed * 100 + attempt)
        r = _try_ax3(level, seed, rng)
        if r:
            return r
    raise RuntimeError("ax3 无法生成")


def _try_ax3(level, seed, rng):
    scene, names, obj, conts = _setting(rng, 2)
    A, B = names
    cs = rng.sample(conts, 4)
    c1 = cs[0]
    o1, o2 = rng.sample(cs[1:3], 2)
    n_int, n_mv = {1: (1, 1), 2: (1, 2), 3: (2, 3)}[level]
    T = lambda h, m: h * 60 + m
    grid = [T(h, m) for h in range(13, 18) for m in range(0, 60, 10)]  # 13:00–17:50
    # 区间边界：leave1 < enter1 [< leave2 < enter2]，每段 ≥ 30 分，最后一次回来 ≤ 16:50
    for _ in range(100):
        pts = sorted(rng.sample([t for t in grid if T(13, 10) <= t <= T(16, 50)], 2 * n_int))
        if all(pts[i + 1] - pts[i] >= 30 for i in range(len(pts) - 1)):
            break
    else:
        return None
    ints = [(pts[2 * i], pts[2 * i + 1]) for i in range(n_int)]
    last_in = ints[-1]
    ids = [t for t in grid if last_in[0] < t < last_in[1]]
    if not ids:
        return None
    tx = rng.choice(ids)  # x：最后一次挪动落在 A 出门期间
    ty_c = [t for t in grid if t > last_in[1]]
    if not ty_c:
        return None
    ty = rng.choice(ty_c)  # y：最后一次挪动在 A 回来之后
    bounds = {p for iv in ints for p in iv}
    early = []
    cand = [t for t in grid if t > T(13, 0) and t < tx and t not in bounds]
    if len(cand) < n_mv - 1:
        return None
    early = sorted(rng.sample(cand, n_mv - 1))
    chain = [c1]
    for _ in range(n_mv):
        chain.append(rng.choice([c for c in cs if c != chain[-1]]))
    placer = rng.choice([A, B])
    base = dict(target=A, obj=obj, scene=scene, containers=cs[:3], B=B, sub=None, chars=[A, B])

    def build(v):
        tl = early + [tx if v == "x" else ty]
        evs = [("intro", placer, c1)]
        timeline = [(T(13, 0), 0, evs[0])]
        for (a_, b_) in ints:
            timeline += [(a_, 1, ("leave", A)), (b_, 1, ("enter", A))]
        for i, t in enumerate(tl):
            timeline.append((t, 2, ("move", B, chain[i], chain[i + 1], None)))
        timeline.sort(key=lambda z: (z[0], z[1]))
        led = simulate([A, B], [z[2] for z in timeline])
        # 叙述：intro 固定第一；其余按固定乱序（x、y 共用同一个乱序，保证两版只差最后一次挪动的钟点）
        return led, tl

    lx, tlx = build("x")
    ly, tly = build("y")
    # 叙述句
    def sent_move(i, t):
        return f"{_clock(t)}，{B}把{obj}从{chain[i]}里拿出来，放进了{chain[i + 1]}里。"
    if n_int == 1:
        iv = ints[0]
        sent_int = (f"{A}在{_clock(iv[0])}出了门，{_clock(iv[1])}回来；出门期间屋里发生的事{A}都没看到，其余时间{A}都在屋里看着。")
    else:
        sent_int = (f"{A}出过两次门：第一次{_clock(ints[0][0])}出去、{_clock(ints[0][1])}回来，"
                    f"第二次{_clock(ints[1][0])}出去、{_clock(ints[1][1])}回来；出门期间屋里发生的事{A}都没看到，其余时间{A}都在屋里看着。")
    intro = (f"下午1点整，{A}和{B}都在{scene}里，{placer}把{obj}放进了{c1}里，两人都看着，旁边还有{o1}和{o2}。")
    # 叙述顺序：把「n_mv 个挪动句 + 1 个区间句」随机排列，要求逆序对数 ≥ 下限，且 x/y 同一排列
    units = list(range(n_mv + 1))  # 0..n_mv-1 = 第 i 次挪动（按钟点序）；n_mv = 区间句
    # 区间句的「钟点位置」：按其最早出门时刻放进钟点序
    key = {i: (tlx[i] if i < n_mv else ints[0][0]) for i in units}
    chron = sorted(units, key=lambda i: min(key[i], tly[i] if i < n_mv else key[i]))
    need = {1: 1, 2: 2, 3: 4}[level]
    for _ in range(200):
        perm = units[:]
        rng.shuffle(perm)
        inv = sum(1 for a in range(len(perm)) for b in range(a + 1, len(perm)) if chron.index(perm[a]) > chron.index(perm[b]))
        if inv >= need:
            break
    else:
        return None

    def story(tl):
        txt = [intro]
        for u in perm:
            txt.append(sent_int if u == n_mv else sent_move(u, tl[u]))
        return "".join(txt)

    A_x, A_y = lx["b1"][A], ly["b1"][A]
    if A_x == A_y or (level >= 2 and A_x == c1):
        return None
    return _finish(f"ax3-L{level}-{seed}", "ax3", level, rng, (story(tlx), lx), (story(tly), ly), A_x, A_y,
                   Q_BELIEF1.format(A=A, obj=obj), base)


# ───────────────────────── ax4：长度与干扰句 ─────────────────────────
def make_ax4(level, seed, n_total=None):
    n_total = n_total or {1: 5, 2: 15, 3: 30}[level]
    rng = random.Random(seed)
    scene, names, obj, conts = _setting(rng, 3)
    A, B, C = names
    cs = rng.sample(conts, 4)
    c1, c2, c3 = cs[:3]
    o1, o2 = rng.sample([c2, c3], 2)
    objs2 = [o for o in SCENES["test"][[s[0] for s in SCENES["test"]].index(scene)][1] if o != obj]
    obj2 = objs2[0]
    base = dict(target=A, obj=obj, scene=scene, containers=[c1, c2, c3], B=B, sub=None)
    chars = [A, B, C]
    base["chars"] = chars
    pair_id = f"ax4-L{level}-{seed}"
    bad_kind = rng.choice(["out", "out", "back"])
    P0 = rng.choice(chars)
    intro = INTRO_T[rng.randrange(2)].format(scene=scene, chars=_join_chars(chars), P=P0, obj=obj, c1=c1, o1=o1, o2=o2)
    n_fill = n_total - 4
    plain = FILL_PLAIN[:]
    rng.shuffle(plain)
    # 干扰句池：普通 / 提到容器 / 另一件物品挪动 / B、C 的小动作（B、C 全程在场）
    kinds = (["plain"] * 4 + ["mention"] * 3 + ["obj2"] * 2 + ["person"] * 3)
    ks = [kinds[i % len(kinds)] if i < len(kinds) else rng.choice(kinds) for i in range(n_fill)]
    rng.shuffle(ks)
    pool, plain_i = [], 0
    obj2_loc = rng.choice(cs)  # 另一件物品的位置：按叙述顺序连贯挪动
    for k in ks:
        if k == "plain":
            pool.append(plain[plain_i] if plain_i < len(plain) else rng.choice(FILL_PLAIN)); plain_i += 1
        elif k == "mention":
            pool.append(rng.choice(FILL_MENTION).format(P=rng.choice([B, C]), X=rng.choice(cs)))
        elif k == "obj2":
            d = rng.choice([c for c in cs if c != obj2_loc])
            pool.append(FILL_OBJ2.format(P=rng.choice([B, C]), o2=obj2, s=obj2_loc, d=d)); obj2_loc = d
        else:
            pool.append(rng.choice(FILL_PERSON).format(P=rng.choice([B, C])))
    # 核心 3 句（intro 之外）的插入位置：干扰句插在核心句之间/之后，x、y 共用同一插法
    slots = sorted(rng.randrange(0, 4) for _ in range(len(pool)))  # 0=intro 后 … 3=最后

    def build(v):
        bad = bad_kind if v == "x" else "watch"
        st = {A: bad, C: "watch"}
        pre, post = PRE[bad]
        core = [intro, pre.format(p=A, scene=scene),
                MOVE_T.format(M=B, obj=obj, src=c1, dst=c2, clauses=_clauses(None, st, [A, C])),
                post.format(p=A, scene=scene)]
        out = []
        for i, s in enumerate(core):
            out.append(s)
            out += [p for p, sl in zip(pool, slots) if sl == i]
        evs = [("intro", P0, c1)] + ([("leave", A)] if bad == "out" else []) + [("move", B, c1, c2, st)] + \
              ([("enter", A)] if bad == "out" else [])
        return "".join(out), _spec(chars, evs)

    x, y = build("x"), build("y")
    for s, _ in (x, y):
        assert s.count("。") == n_total, (s.count("。"), n_total)
    return _finish(pair_id, "ax4", level, rng, x, y, x[1]["b1"][A], y[1]["b1"][A],
                   Q_BELIEF1.format(A=A, obj=obj), base)


MAKERS = {"ax1": make_ax1, "ax2": make_ax2, "ax3": make_ax3, "ax4": make_ax4}
SEED0 = {"ax1": 4_100_000, "ax2": 4_200_000, "ax3": 4_300_000, "ax4": 4_400_000}


def make_pair(axis, level, seed):
    return MAKERS[axis](level, seed)


def generate(n_pairs=15):
    """12 格 × n 对。种子 = SEED0[轴] + 级×1000 + i。返回题目列表（每对 2 道信念题 + 1 道现实控制）。"""
    out = []
    for ax in AXES:
        for lv in LEVELS:
            for i in range(n_pairs):
                items = make_pair(ax, lv, SEED0[ax] + lv * 1000 + i)
                for it in items:
                    it["key"] = f'{it["pair_id"]}|{it["version"]}|{it["qkind"]}'
                out += items
    return out


# ───────────────────────── 探针：默认读法（不设答案）─────────────────────────
PROBE_Q = "故事结束时，{A}以为{obj}在哪里？"
PROBE_STAY = ["{A}也在{scene}里。", "{A}在{scene}里整理东西。", "{A}就在屋里。", "{A}在一旁忙着自己的事。"]
PROBE_BACK = ["{A}出门取了个东西，很快回来了。", "{A}出去接了个电话，回来了。"]


def make_probes(n=20, seed0=4_500_000):
    """只写在场、不写看没看着。两型各 n/2：stay（挪动时 A 在屋里，没写看着）、back（A 出门又回来，之后才挪动）。
    不设答案：new = 挪动后的位置，old = 原位置。选项位置按奇偶平衡。"""
    items = []
    for i in range(n):
        rng = random.Random(seed0 + i)
        scene, names, obj, conts = _setting(rng, 2)
        A, B = names
        c1, c2, c3 = rng.sample(conts, 3)
        o1, o2 = rng.sample([c2, c3], 2)
        kind = "stay" if i % 2 == 0 else "back"
        intro = f"{scene}里，{A}和{B}在忙着，{B}把{obj}放进了{c1}里，旁边还有{o1}和{o2}。"
        mvs = f"{B}把{obj}从{c1}里拿出来，放进了{c2}里。"
        if kind == "stay":
            story = intro + rng.choice(PROBE_STAY).format(A=A, scene=scene) + mvs
        else:
            story = intro + rng.choice(PROBE_BACK).format(A=A) + mvs
        opts = [c1, c2] if (i // 2) % 2 == 0 else [c2, c1]
        items.append(dict(key=f"probe-{kind}-{i}", pair_id=f"probe-{i}", type="probe", qkind="probe", axis="probe", level=0,
                          version=kind, story=story, question=PROBE_Q.format(A=A, obj=obj), options=opts,
                          new=c2, old=c1, target=A, obj=obj, scene=scene, answer=None, main=False))
    return items


# ───────────────────────── 新增捷径规则（预登记，只看字面）─────────────────────────
def _moves_in(story):
    return [(m.start(), m.group(1), m.group(2)) for m in re.finditer(r"从(.+?)里拿出来，放进了(.+?)里", story)]


def sc_first_container(it, rng):
    """原位：选 intro 里放进去的容器（第一个出现的选项）。"""
    return min(it["options"], key=lambda o: it["story"].find(o) if o in it["story"] else 10**6)


def sc_final_dst(it, rng):
    """现实：选目标物品最后一次挪动的去向（按叙述顺序）。"""
    mv = [m for m in _moves_in(it["story"]) if it["obj"] in it["story"][max(0, m[0] - 6):m[0]]] or _moves_in(it["story"])
    d = mv[-1][2] if mv else None
    return d if d in it["options"] else rng.choice(it["options"])


def sc_narr_last_dst(it, rng):
    """叙述最后一次挪动的去向（ax3 乱序时 ≠ 钟点最后一次）。"""
    return sc_final_dst(it, rng)


def sc_clock_last_dst(it, rng):
    """ax3：钟点最晚的那次挪动的去向（= 现实）；其它轴退回 sc_final_dst。"""
    ms = [(m.group(1), m.group(2), m.group(3), m.group(4)) for m in
          re.finditer(r"下午(\d+)点(整|半|\d+分)，.+?从(.+?)里拿出来，放进了(.+?)里", it["story"])]
    if not ms:
        return sc_final_dst(it, rng)
    def mins(h, m):
        return int(h) * 60 + (0 if m == "整" else 30 if m == "半" else int(m[:-1]))
    d = max(ms, key=lambda z: mins(z[0], z[1]))[3]
    return d if d in it["options"] else rng.choice(it["options"])


def sc_out_means_old(it, rng):
    """ax1/2/4：目标人物有「出」字（走出/在门外/背对着）就选原位 = intro 容器，否则选最后去向。"""
    A = it["target"]
    s = it["story"]
    miss = re.search(re.escape(A) + r"(走出了|背对着没看|在门外)", s) is not None
    return sc_first_container(it, rng) if miss else sc_final_dst(it, rng)


LADDER_RULES = {
    "first_container": sc_first_container,
    "final_dst": sc_final_dst,
    "clock_last_dst": sc_clock_last_dst,
    "out_means_old": sc_out_means_old,
}
