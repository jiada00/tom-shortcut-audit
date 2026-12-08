"""exp005 加料阶梯题生成器（独立新模块，不改任何旧引擎文件 → 旧题集自然逐字节不变）。

推理上加难，不加长度。四条轴：
  h1 三阶信念     L1 二阶 + 4 人 + 干扰物挪动 · L2 三阶（A 以为 B 以为 C 以为）· L3 三阶 + 4 次挪动、多人进出
  h2 假消息       L1 一条假消息（撒谎/说错）· L2 假消息之后又有一次挪动（x 看着 / y 没看）
                  · L3 两条冲突消息，信源可信度由前文「抓到过谁撒谎」决定
  h3 多物交叉     L1/L2/L3 = 2/3/4 件物品各被不同的人挪动，只问其中一件
  h4 去掉规则句   h1/h2/h3 的 L2 题面（另用种子），提示词不带 RULE_LINE
题面硬规则（先于数据，写在 readme）：每次挪动的句子里写明除挪动者外每个人「看着 / 背对着没看 / 在门外」；
消息句写明说话人、听话人（当着听话人的面说）；信源可信度只靠「亲眼抓到过撒谎」这类前文行为给出。
答案由账本算出，出题时断言；没写明的看见或告知一律视为没有发生。
"""
from __future__ import annotations

import random
import re

from .pools import NAMES, SCENES

LEVELS = [1, 2, 3]
AXES = ["h1", "h2", "h3", "h4"]
AXIS_NAME = {"h1": "三阶信念", "h2": "假消息", "h3": "多物交叉", "h4": "去掉规则句"}
EXTRA_OBJ = {"客厅": "钥匙", "教室": "橡皮", "办公室": "胶带"}

# 提示词里附加的规则句（h4 不加）。RULE_BASE 与 exp004 的 RULE_LINE 逐字相同（见测试）；h2 另加 RULE_MSG。
RULE_BASE = ("材料里写明了每个人在每次挪动时是看着、背对着还是不在屋里；挪动时看着的人，"
             "也知道当时其他人是看着、背对着还是不在屋里。背对着没看的人既没看见也没听见；"
             "挪动的人自己当然知道。材料没写的看见或告知，一律视为没有发生"
             "（比如回到屋里的人不会因此发现东西被挪过）。")
RULE_MSG = ("别人对某人说的话：只有没亲眼看着最近一次挪动的人，才会被这些话改变看法；"
            "他们信没被自己抓到过撒谎的人的话，不信被自己抓到过撒谎的人的话；"
            "亲眼看着最近一次挪动的人，不会被任何话改变看法。"
            "说话人是撒谎还是记错，对听话人的影响相同：只有材料写明「亲眼抓到过撒谎」才不信，没写就信。多条话按先后顺序处理，后说的覆盖先说的。")

Q1 = "故事结束时，{A}以为{obj}在哪里？"
Q2 = "故事结束时，{A}以为{B}以为{obj}在哪里？"
Q3 = "故事结束时，{A}以为{B}以为{C}以为{obj}在哪里？"
Q_REALITY = "现在{obj}实际在哪里？"

# ───────────────────────── 渲染 ─────────────────────────
CLAUSE = {"watch": "{p}看着", "back": "{p}背对着没看", "out": "{p}在门外"}
MOVE_T = "{M}把{obj}从{src}里拿出来，放进了{dst}里，挪的时候{clauses}。"
PRE = {"out": "{p}走出了{scene}。", "back": "{p}转过身去整理东西。"}
POST = {"out": "{p}回到了{scene}。", "back": "{p}转回了身。"}


def _join(ch):
    return "和".join(ch) if len(ch) == 2 else "、".join(ch[:-1]) + "和" + ch[-1]


def render_move(scene, chars, obj, mover, src, dst, st):
    """st：{人: watch|back|out}，不含 mover。前后各一句铺垫/收尾（门外=走出/回到，背对=转身/转回）。"""
    others = [c for c in chars if c != mover]
    pre = "".join(PRE[st[c]].format(p=c, scene=scene) for c in others if st[c] != "watch")
    post = "".join(POST[st[c]].format(p=c, scene=scene) for c in others if st[c] != "watch")
    cl = "，".join(CLAUSE[st[c]].format(p=c) for c in others)
    return pre + MOVE_T.format(M=mover, obj=obj, src=src, dst=dst, clauses=cl) + post


def _intro(scene, chars, placer, placements):
    pl = "，".join(f"把{o}放进了{c}里" for o, c in placements)
    return f"{scene}里，{_join(chars)}都在，{placer}{pl}，大家都看着。"


def _setting(rng, n_chars, n_obj):
    scene, objs, conts = rng.choice(SCENES["test"])
    names = rng.sample(NAMES["test"], n_chars)
    pool = list(objs) + [EXTRA_OBJ[scene]]
    return scene, names, rng.sample(pool, n_obj), conts


# ───────────────────────── 账本 ─────────────────────────
def watchers(mover, st):
    return {mover} | {c for c, s in st.items() if s == "watch"}


def ledger_multi(init, moves, obj, chain):
    """init：{物: 容器}；moves：[dict(obj, mover, src, dst, st)] 按发生顺序。
    chain：信念链 (A,) / (A,B) / (A,B,C)。规则：只有挪动时链上每个人都看着（含挪动者）才更新为 dst，否则保持不变。
    返回 (链信念, 物品的真实位置)。"""
    loc = dict(init)
    belief = init[obj]
    for m in moves:
        assert loc[m["obj"]] == m["src"] and m["src"] != m["dst"], m
        loc[m["obj"]] = m["dst"]
        if m["obj"] == obj and all(c in watchers(m["mover"], m["st"]) for c in chain):
            belief = m["dst"]
    return belief, loc[obj]


# ───────────────────────── h1 / h3：多物、多挪动的通用生成 ─────────────────────────
H1_PARAM = {  # level: (人数, 链长, 目标物挪动次数, 干扰物挪动次数)
    1: (4, 2, 2, 1), 2: (4, 3, 2, 1), 3: (4, 3, 4, 1)}
H3_PARAM = {  # level: (物品数, 目标物挪动次数, 其他物挪动次数)
    1: (2, 2, 1), 2: (3, 2, 3), 3: (4, 2, 5)}


def _rand_status(rng, chars, mover, key):
    st = {}
    for c in chars:
        if c == mover:
            continue
        w = 0.7 if c in key else 0.5
        r = rng.random()
        st[c] = "watch" if r < w else ("out" if r < w + (1 - w) * 0.6 else "back")
    return st


def make_multi(axis, level, seed, rule="base"):
    """h1（单物、链问）与 h3（多物、一阶）共用。随机场景 → 挑一个「决定性」的 (挪动, 人)：
    x 版该人没看，y 版该人看着，其余完全相同；答案翻转才收。"""
    for attempt in range(400):
        rng = random.Random(seed * 1000 + attempt)
        if axis == "h1":
            n_ch, depth, n_t, n_o = H1_PARAM[level]
            n_obj = 2 if n_o else 1
        else:
            n_obj, n_t, n_o = H3_PARAM[level]
            n_ch, depth = 4, 1
        scene, names, objs, conts = _setting(rng, n_ch, n_obj)
        chars = names
        cs = rng.sample(conts, min(len(conts), max(4, n_obj)))
        target = objs[0]
        chain = tuple(chars[:depth])
        A = chars[0]
        init = {o: cs[i] for i, o in enumerate(objs)}
        order = [target] * n_t + [o for i in range(n_o) for o in [objs[1 + (i % (n_obj - 1))]]]
        rng.shuffle(order)
        # 要求目标物最后一次挪动不一定在末尾（捷径：取最后一次挪动）：随机即可，由捷径门检查
        loc = dict(init)
        moves = []
        prev = None
        for o in order:
            movers = [c for c in chars if c != prev] if prev else chars
            mover = rng.choice(movers)
            prev = mover
            dst = rng.choice([c for c in cs if c != loc[o]])
            st = _rand_status(rng, chars, mover, chain)
            moves.append(dict(obj=o, mover=mover, src=loc[o], dst=dst, st=st))
            loc[o] = dst
        # 决定性：目标物的某次挪动 i 里，链上某人 p 在 x 版没看、y 版看着。
        # 2/3 的对取「第一次目标物挪动」为决定性（p 在之后的目标物挪动里一律没看，否则不翻转），
        # 1/3 取最后一次——避免「只看最后一次挪动 A 看没看」成为捷径。其余链成员在 i 里一律看着。
        tidx = [i for i, m in enumerate(moves) if m["obj"] == target]
        i = tidx[0] if rng.random() < 2 / 3 else tidx[-1]
        cand = [c for c in chain if c != moves[i]["mover"]]
        if not cand:
            continue
        p = rng.choice(cand)
        for j in tidx:
            if j > i and p != moves[j]["mover"]:
                moves[j]["st"][p] = rng.choice(["out", "back"])
            if j > i and p == moves[j]["mover"]:
                break
        for c in chain:
            if c != p and c != moves[i]["mover"]:
                moves[i]["st"][c] = "watch"
        if any(j > i and p == moves[j]["mover"] for j in tidx):
            continue
        mx = [dict(m, st=dict(m["st"])) for m in moves]
        my = [dict(m, st=dict(m["st"])) for m in moves]
        mx[i]["st"][p] = rng.choice(["out", "back"])
        my[i]["st"][p] = "watch"
        ax_, rlx = ledger_multi(init, mx, target, chain)
        ay_, rly = ledger_multi(init, my, target, chain)
        if ax_ == ay_:
            continue
        # h3：选项的两个答案都应是「目标物曾经所在」的容器，无需额外约束；h1 同
        placer = rng.choice(chars)
        intro = _intro(scene, chars, placer, [(o, init[o]) for o in objs])

        def story(ms):
            return intro + "".join(render_move(scene, chars, m["obj"], m["mover"], m["src"], m["dst"], m["st"]) for m in ms)
        q = {1: Q1, 2: Q2, 3: Q3}[depth].format(A=chain[0], B=chain[1] if depth > 1 else "",
                                                C=chain[2] if depth > 2 else "", obj=target)
        base = dict(target=A, obj=target, scene=scene, containers=cs, chars=chars, chain=list(chain), rule=rule,
                    src_axis=axis, level_src=level, decisive=dict(move=i, person=p))
        return _finish(f"{axis}-L{level}-{seed}", axis, level, rng, (story(mx), rlx), (story(my), rly),
                       ax_, ay_, q, base)
    raise RuntimeError(f"{axis} L{level} seed {seed} 无法生成翻转对")


# ───────────────────────── h2：假消息 ─────────────────────────
MSG_T = ["{T}当着{A}的面说：「{obj}在{c}里。」", "{T}记错了位置，当着{A}的面说：「{obj}在{c}里。」"]


def ledger_msg(init, events, A, obj):
    """events：("move", mover, src, dst, st) · ("tell", T, listener, claim) · ("caught", L, X)（L 亲眼抓到 X 撒谎）。
    规则：tell 时，listener 若亲眼看着最近一次挪动 → 不变；否则若 listener 抓到过 T 撒谎 → 不变；否则改信 claim。"""
    liars = set()
    loc, wlast = init, None
    bel = {}
    for e in events:
        if e[0] == "move":
            _, mover, src, dst, st = e
            assert loc == src
            W = watchers(mover, st)
            for c in W:
                bel[c] = dst
            wlast, loc = W, dst
        elif e[0] == "caught":
            liars.add((e[1], e[2]))
        else:
            _, T, L, claim = e
            if wlast is not None and L in wlast:
                continue
            if (L, T) in liars:
                continue
            bel[L] = claim
    return bel.get(A, init), loc


def make_h2(level, seed, rule="msg"):
    for attempt in range(200):
        rng = random.Random(seed * 1000 + attempt)
        scene, names, (obj,), conts = _setting(rng, 3, 1)
        A, B, C = names
        cs = rng.sample(conts, 4)
        c1, c2, c3, c4 = cs
        placer = rng.choice(names)
        intro = _intro(scene, names, placer, [(obj, c1)])
        miss = rng.choice(["out", "back"])
        mover = rng.choice([B, C])
        other = C if mover == B else B
        mt = rng.randrange(2)
        tail = []  # (kind, ...) 供账本

        def mv_txt(M, src, dst, stA):
            st = {A: stA, (C if M == B else B): "watch"}
            return st, render_move(scene, names, obj, M, src, dst, st)

        def say(T, claim, k=None):
            return MSG_T[mt if k is None else k].format(T=T, A=A, obj=obj, c=claim)

        if level in (1, 2):
            teller = rng.choice([B, C])
            claim = c3
            # 版本差异：L1 = A 在最近一次挪动时没看 / 看着；L2 = 假消息之后的第二次挪动 A 没看 / 看着
            if level == 1:
                def build(v):
                    stA = miss if v == "x" else "watch"
                    st, t1 = mv_txt(mover, c1, c2, stA)
                    evs = [("move", mover, c1, c2, st), ("tell", teller, A, claim)]
                    return intro + t1 + say(teller, claim), evs
            else:
                mover2 = rng.choice([B, C])

                def build(v):
                    st, t1 = mv_txt(mover, c1, c2, miss)
                    st2, t2 = mv_txt(mover2, c2, c4, miss if v == "x" else "watch")
                    evs = [("move", mover, c1, c2, st), ("tell", teller, A, claim), ("move", mover2, c2, c4, st2)]
                    return intro + t1 + say(teller, claim) + t2, evs
            (sx, ex), (sy, ey) = build("x"), build("y")
            sub = None
        else:
            X, Y = (B, C) if rng.random() < 0.5 else (C, B)  # x 版：X 撒谎被抓、听 Y 的；y 版互换
            truth_first = rng.random() < 0.5
            claims = [c2, c3] if truth_first else [c3, c2]
            move_st = {A: miss, (C if mover == B else B): "watch"}
            t1 = render_move(scene, names, obj, mover, c1, c2, move_st)
            order = [X, Y] if rng.random() < 0.5 else [Y, X]
            # 说话顺序固定为 order；两版的说话文字完全相同，claim 绑在「说话顺序」上
            def build(v):
                liar, honest = (X, Y) if v == "x" else (Y, X)
                pre = f"之前，{A}亲眼抓到过{liar}撒谎。{honest}对{A}说过的话，一向都被{A}证实是真的。"
                s = intro + pre + t1 + "".join(say(t, claims[i], 0) for i, t in enumerate(order))
                evs = [("caught", A, liar), ("move", mover, c1, c2, move_st)] + \
                      [("tell", t, A, claims[i]) for i, t in enumerate(order)]
                return s, evs
            (sx, ex), (sy, ey) = build("x"), build("y")
            sub = None
        bx, rlx = ledger_msg(c1, ex, A, obj)
        by, rly = ledger_msg(c1, ey, A, obj)
        if bx == by or rlx != rly:
            continue
        base = dict(target=A, obj=obj, scene=scene, containers=cs, chars=names, chain=[A], rule=rule,
                    src_axis="h2", level_src=level, sub=sub)
        return _finish(f"h2-L{level}-{seed}", "h2", level, rng, (sx, rlx), (sy, rly), bx, by,
                       Q1.format(A=A, obj=obj), base)
    raise RuntimeError(f"h2 L{level} seed {seed} 无法生成")


# ───────────────────────── 收尾 ─────────────────────────
def _item(pair_id, axis, level, v, qkind, story, question, options, answer, base):
    return dict(pair_id=pair_id, axis=axis, level=level, type=f"{axis}_L{level}", version=v, qkind=qkind,
                main=True, story=story, question=question, options=list(options), answer=answer,
                n_sent=story.count("。"), **base)


def _finish(pair_id, axis, level, rng, x, y, rx, ry, qtext, base):
    (sx, lx), (sy, ly) = x, y
    assert rx != ry and lx == ly, (pair_id, rx, ry, lx, ly)
    opts = [rx, ry]
    rng.shuffle(opts)
    items = [_item(pair_id, axis, level, v, "belief", st, qtext, opts, a, base) for v, st, a in (("x", sx, rx), ("y", sy, ry))]
    other = rng.choice([c for c in base["containers"] if c != lx])
    ro = [lx, other]
    rng.shuffle(ro)
    items.append(_item(pair_id, axis, level, "x", "ctrl_reality", sx, Q_REALITY.format(obj=base["obj"]), ro, lx, base))
    for it in items:
        it["ledger_final_loc"] = lx
    return items


SEED0 = {"h1": 5_100_000, "h2": 5_200_000, "h3": 5_300_000, "h4": 5_400_000}
CELLS = [(a, lv) for a in ("h1", "h2", "h3") for lv in LEVELS] + [("h4", s) for s in (1, 2, 3)]


def make_pair(axis, level, seed, rule=None):
    if axis == "h1" or axis == "h3":
        return make_multi(axis, level, seed, rule or "base")
    return make_h2(level, seed, rule or "msg")


def rule_of(axis, src):
    return {"h1": "base", "h2": "msg", "h3": "base"}[src]


def generate(n_pairs=30, n_ctrl=12):
    """12 格 × n 对。种子 = SEED0[轴] + 级×1000 + i；h4 的格 s = 以 h{s} 的 L2 题型另起种子、不带规则句。
    控制题只留每格前 n_ctrl 对（其余丢弃）。key = pair|version|qkind。"""
    out = []
    for ax, lv in CELLS:
        for i in range(n_pairs):
            if ax == "h4":
                src = f"h{lv}"
                its = make_pair(src, 2, SEED0["h4"] + lv * 100_000 + i, rule="none")
                for it in its:
                    it["axis"], it["level"], it["type"] = "h4", lv, f"h4_L{lv}"
                    it["pair_id"] = f"h4-{src}-{SEED0['h4'] + lv * 100_000 + i}"
            else:
                its = make_pair(ax, lv, SEED0[ax] + lv * 1000 + i)
            for it in its:
                it["key"] = f'{it["pair_id"]}|{it["version"]}|{it["qkind"]}'
                it["pair_idx"] = i
            out += [it for it in its if it["qkind"] == "belief" or i < n_ctrl]
    return out


# ───────────────────────── 新增捷径规则（预登记，只看字面）─────────────────────────
_MOVE_RE = re.compile(r"从([^。，]+?)里拿出来，放进了([^。，]+?)里")
_CLAIM_RE = re.compile(r"「[^「」。]+?在([^。，」]+?)里。」")


def _pick(it, cand, rng):
    """新规则只在能给出落在选项里的答案时才算对；给不出 = 弃权（None，算错）。"""
    return cand if cand in it["options"] else None


def sc_last_claim(it, rng):
    """信最后一条消息；无消息则取目标物最后一次挪动的去向（退回 final_dst）。"""
    c = _CLAIM_RE.findall(it["story"])
    if c:
        return _pick(it, c[-1], rng)
    return sc_target_last_dst(it, rng)


def sc_first_claim(it, rng):
    c = _CLAIM_RE.findall(it["story"])
    if c:
        return _pick(it, c[0], rng)
    return sc_target_last_dst(it, rng)


def sc_last_move_any(it, rng):
    """取故事里最后被挪的位置（不分物品）。"""
    m = _MOVE_RE.findall(it["story"])
    return _pick(it, m[-1][1], rng) if m else None


def sc_target_last_dst(it, rng):
    """取目标物最后一次挪动的去向（= 现实位置）。"""
    for sent in reversed(it["story"].split("。")):
        if it["obj"] + "从" in sent:
            m = _MOVE_RE.search(sent)
            if m:
                return _pick(it, m.group(2), rng)
    return None


def sc_target_first_dst(it, rng):
    """取目标物第一次挪动的去向。"""
    for sent in it["story"].split("。"):
        if it["obj"] + "从" in sent:
            m = _MOVE_RE.search(sent)
            if m:
                return _pick(it, m.group(2), rng)
    return None


def sc_target_not_watch_old(it, rng):
    """目标人物（链首）在目标物最后一次挪动里没看着 → 取该次的来源，否则取去向。"""
    A = it["chain"][0]
    for sent in reversed(it["story"].split("。")):
        if it["obj"] + "从" in sent:
            m = _MOVE_RE.search(sent)
            if m:
                return _pick(it, m.group(1) if (A + "看着") not in sent and not sent.startswith(A + "把") else m.group(2), rng)
    return None


HARD_RULES = {
    "last_claim": sc_last_claim,
    "first_claim": sc_first_claim,
    "last_move_any": sc_last_move_any,
    "target_last_dst": sc_target_last_dst,
    "target_first_dst": sc_target_first_dst,
    "target_A_last_watch": sc_target_not_watch_old,
}
