"""exp023 出题器：五型（A know / B when / C source / D false belief / E slip）× 三档，成对 / 最小对。

金标一律从账本（know_ledger.simulate_k）推出，不手填。每对 = 同一骨架、两版只差「翻转字段」
（房间词 / 送达房间 / 问句对象），其余事件、模板编号、干扰句逐字相同。
默认只用 dev 池；val / sealed 池经 use_split 切换（v5.1）。
"""
from __future__ import annotations

import contextlib
import random

from . import know_pools as P
from .know_ledger import KEvent, LedgerError, belief2, meta_knows, simulate_k, witness_set

NULL_A = "没听到过这回事"
NONE_C = "源头没人亲眼见到"
NONE_E = "都没有穿帮"
TYPES = ["A", "B", "C", "D", "E"]
N_DISTRACT = {0: 2, 1: 4, 2: 6}  # 难档 → 干扰句数
JOINT = [(a, b) for a in range(4) for b in range(4)]  # 16 种两版金位置联合


_SPLIT = "dev"  # v5.1：词池分池（dev / val / sealed）。默认 dev，行为与 v5 冻结版逐字相同；val / sealed 由 use_split 临时切换


@contextlib.contextmanager
def use_split(split):
    """临时切换词池（人名 / 场景 / 话题 / 物品 / 容器）。只换池，不改任何渲染与出题逻辑。"""
    global _SPLIT
    if split not in P.NAMES:
        raise ValueError(split)
    old, _SPLIT = _SPLIT, split
    try:
        yield
    finally:
        _SPLIT = old


DROPPED_CELLS = {("C", 0)}  # v5：C0 弃格（first_teller 结构捷径）；开发集照出只作报告，验证 / 封存集不生成


def cells(split="dev"):
    """某个集合要生成的 (型, 档) 格。dev 全出（含弃格，只作报告）；val / sealed 去掉弃格。"""
    # v8：二阶两格接在原 15 / 14 格之后，原格的格序号 ci（→ 种子）不变
    return [(t, k) for t in TYPES for k in (0, 1, 2) if split == "dev" or (t, k) not in DROPPED_CELLS] + [(t, 1) for t in SECOND]


class Retry(Exception):
    pass


# ───────────────────────── 渲染 ─────────────────────────

def surf(room, seed, i, slot):
    """v6（内部决策记录）：取消房间别名，恒回主词。签名保留（render、知识控制题仍按此调用）。
    v5 的别名取词（只依赖 (seed, i, slot)）已停用；`know_pools.ROOM_SURF` / `ROOM_ALIAS` 词表留着不删，v6 不再使用。
    取词用独立 Random、不消耗 render 主 rng，所以 v6 = run5 同种子故事 `unalias` 后的逐字结果（除因门重试换题的）。"""
    return room


def render(chars, events, infos, seed, pub=False, stable=False):
    """事件 → 文本。返回 (句子列表, 句→事件下标映射)。模板编号由 seed 决定（两版同 seed ⇒ 同模板）。
    pub=True（v7，B 型用）：tell 一律用公开句式（当着屋里所有人说 / 大声喊），与账本「同屋都听见」一致。"""
    rng = random.Random(seed)
    sents, owner = [], []
    n_place = 0
    while n_place < len(events) and events[n_place].kind == "place":
        n_place += 1
    lst = "，".join(f"{e.actor}在{surf(e.room, seed, 0, j)}" for j, e in enumerate(events[:n_place]))
    sents.append(rng.choice(P.PLACE).format(list=lst))
    owner.append(list(range(n_place)))
    circ = 0
    main_rng = rng
    for i in range(n_place, len(events)):
        e = events[i]
        if stable:  # v8 二阶格：模板按「事件内容」取，与句序无关 ⇒ 互换块挪位不改任何句子的模板（旧格 stable=False，逐字不变）
            rng = random.Random(f"{seed}|{e.kind}|{e.actor}|{e.room}|{e.info}|{e.val}|{e.audience}|{e.channel}|{e.text}|{e.tag}")
        else:
            rng = main_rng
        inf = infos.get(e.info)
        pre = f"{e.t}，" if e.t else ""
        room = surf(e.room, seed, i, 0) if e.room else ""
        if e.kind == "goto":
            s = rng.choice(P.GOTO).format(c=e.actor, room=room)
        elif e.kind in ("reveal", "change"):
            if inf["kind"] == "F":
                if e.actor:
                    s = rng.choice(P.REVEAL_F).format(A=e.actor, room=room, topic=inf["label"], val=e.val)
                else:
                    s = rng.choice(P.REVEAL_F_NOACT).format(room=room, topic=inf["label"], val=e.val)
            else:
                tp = P.REVEAL_L if e.kind == "reveal" else P.CHANGE_L
                s = rng.choice(tp).format(A=e.actor, room=room, obj=inf["label"], val=e.val)
        elif e.kind == "tell" and e.tag == "relay":
            s = rng.choice(P.TELL_RELAY).format(S=e.actor, room=room, obj=inf["label"], aud="、".join(e.audience))
        elif e.kind == "tell":
            claim = f"{inf['label']}{e.val}" if inf["kind"] == "F" else f"{inf['label']}在{e.val}"
            if e.channel == "face":
                s = rng.choice(P.TELL_FACE_PUB if pub else P.TELL_FACE).format(S=e.actor, room=room, aud="、".join(e.audience), claim=claim)
            else:
                s = rng.choice(P.TELL_REMOTE_PUB if pub else P.TELL_REMOTE).format(S=e.actor, room=room, claim=claim)
        elif e.kind == "filler":
            s = e.text
        else:
            raise LedgerError("无法渲染 " + e.kind)
        if e.tag.startswith("use"):
            s = P.CIRCLED[circ] + s
            circ += 1
        sents.append(pre + s)
        owner.append([i])
    return sents, owner


# ───────────────────────── 干扰句 ─────────────────────────

def insert_distractors(evlists, chars, forbid, n, rng, target_kind, target_label, target_vals, infos, pools,
                       avoid=frozenset(), avoid_tpl=None, block=None, quiet=None, floor=None):
    """往所有版本的事件表里插同样的 n 条干扰（另一条信息的 reveal / 流言 / 环境闲笔）。
    reveal 的宣布者须不在 forbid、且在各版该处房间相同。
    v7（reviewer 外审 P0-1 / P2）：avoid = 流言里不得写出的取值（A：本题话题在故事里出现过的真值；D：两版金值）；
    avoid_tpl = 只对这些模板生效（None = 所有流言模板）。draw 序列不变：原 draw 到 avoid 里的值，改用独立 Random 另取，
    不消耗主 rng，所以没撞上 avoid 的题与 v6 逐字相同。"""
    k = 0
    for _ in range(n):
        base = evlists[0]
        n_place = sum(1 for e in base if e.kind == "place")
        pos = rng.randint(n_place if floor is None else floor, len(base))  # floor（exp024）：干扰不得插在该下标之前；None = 旧行为逐字不变
        if block:  # v8 二阶格：不许插进两版互换块内部（落在块内 ⇒ 挪到块前；不额外消耗 rng）。block=None 时与旧版逐字相同
            idx = [j for j, e in enumerate(base) if id(e) in block]
            if idx and min(idx) < pos <= max(idx):
                pos = min(idx)
            if quiet is not None and idx:  # r4 自查（AM）：开场宣布 → 互换块之间不放干扰（落进去 ⇒ 挪到开场宣布之前；不额外消耗 rng）
                lo = next(j for j, e in enumerate(base) if id(e) == quiet)
                if lo < pos <= min(idx):
                    pos = lo
        r = rng.random()
        if r < 0.45:
            # 另一条信息的 reveal
            rooms_per = []
            ok = None
            for c in chars:
                if c in forbid:
                    continue
                rs = []
                for ev in evlists:
                    led = simulate_k(chars, ev[:pos])
                    rs.append(led.rooms.get(c) if ev[:pos] else None)
                if rs[0] is not None and all(x == rs[0] for x in rs):
                    ok = (c, rs[0]) if ok is None or rng.random() < 0.5 else ok
            if ok is None:
                r = 0.7
            else:
                c, room = ok
                k += 1
                iid = f"x{k}"
                if target_kind == "L":
                    obj, conts = pools["obj"].pop(), pools["cont"]
                    infos[iid] = dict(kind="L", label=obj)
                    val = rng.choice(conts)
                    if pools.get("cont_unique") and len(conts) > 1:  # r3 P2-5：DM 干扰物不共用容器（原 15 格不设此键，逐字不变）
                        pools["cont"] = [x for x in conts if x != val]
                else:
                    topic, vals = pools["fact"].pop()
                    infos[iid] = dict(kind="F", label=topic)
                    val = rng.choice(vals[:3])
                for ev in evlists:
                    ev.insert(pos, KEvent("reveal", actor=c, room=room, info=iid, val=val, tag="distractor"))
                continue
        if r < 0.8:
            v = rng.choice(target_vals)
            tpl = rng.choice(P.RUMOR_F if target_kind == "F" else P.RUMOR_L)
            if v in avoid and (avoid_tpl is None or tpl in avoid_tpl):
                alt = [x for x in target_vals if x not in avoid]
                v = random.Random(f"avoid{pos}{v}{k}{len(evlists[0])}").choice(alt)
            if target_kind == "F":
                txt = tpl.format(topic=target_label, val=v)
            else:
                txt = tpl.format(obj=target_label, val=v)
        else:
            txt = rng.choice(P.AMBIENT)
        for ev in evlists:
            ev.insert(pos, KEvent("filler", text=txt, tag="distractor"))


def _pools(rng, topic=None):
    objs = list(P.OBJECTS[_SPLIT])
    rng.shuffle(objs)
    facts = [f for f in P.FACTS[_SPLIT] if f[0] != topic]
    rng.shuffle(facts)
    return dict(obj=objs, fact=facts, cont=P.CONTAINERS[_SPLIT][0])


# ───────────────────────── 构造器 ─────────────────────────
# 每个构造器返回 dict(chars, evs=[ev_v0, ev_v1], infos, forbid, target kind/label/vals, meta, opts, gold=[g0, g1], question=[q0, q1])


def _setup(rng):
    scene, rooms = rng.choice(P.SCENES[_SPLIT])
    rooms = list(rooms)
    rng.shuffle(rooms)
    names = rng.sample(P.NAMES[_SPLIT], 8)
    return scene, rooms, names


def build_A(rng, tier, cls):
    scene, rooms, names = _setup(rng)
    topic, vals = rng.choice(P.FACTS[_SPLIT])
    vals3 = list(vals[:3])
    rng.shuffle(vals3)
    infos = {"I": dict(kind="F", label=topic)}
    if cls in (1, 2):
        M, X, T, Y = names[:4]
        chars = [M, X, T, Y]
        e0, e1, e2 = rooms[:3]
        v = vals3[0]
        evs = []
        for flip in (0, 1):
            if cls == 1:
                tr = e0 if flip == 0 else e1
                ev = [KEvent("place", actor=M, room=e0), KEvent("place", actor=X, room=e0),
                      KEvent("place", actor=T, room=tr), KEvent("place", actor=Y, room=e2),
                      KEvent("reveal", actor=M, room=e0, info="I", val=v)]
            else:
                dest = e1 if flip == 0 else e2
                ev = [KEvent("place", actor=M, room=e0), KEvent("place", actor=X, room=e0),
                      KEvent("place", actor=T, room=e1), KEvent("place", actor=Y, room=e2),
                      KEvent("reveal", actor=M, room=e0, info="I", val=v),
                      KEvent("tell", actor=M, room=dest, info="I", val=v, audience=(T,), channel="remote", tag="flip")]
            evs.append(ev)
        meta = dict(cls=cls)
    else:  # 3 stale：翻转 T 在不在第二次宣布的房间
        M, X, T, Y = names[:4]
        chars = [M, X, T, Y]
        evs, meta = _stale_events(rng, chars, rooms, m=1, kind="F", vals=vals3[:2], info="I")
        meta["cls"] = 3
    opts = [f"{topic}{x}" for x in vals3] + [NULL_A]
    return dict(chars=chars, evs=evs, infos=infos, forbid={T}, tkind="F", tlabel=topic, tvals=vals3,
                opts=opts, T=T, qtype="A", pools=_pools(rng, topic), meta=meta, topic=topic, vals3=vals3,
                question=Q_A(T, topic), scene=scene)


def Q_A(T, topic):
    return P.Q_A1.format(T=T, topic=topic)


def _stale_events(rng, chars, rooms, m, kind, vals, info):
    """M 先在 e0 宣布 V0（T 在场），然后 m 次变更；T 在第 j 次变更时在场 ⇔ r_j = e_j。翻转最后一个在场次。"""
    M, X, T, Y = chars[0], chars[1], chars[2], chars[3]
    e = [rooms[0]]
    for j in range(1, m + 1):
        e.append(rng.choice([r for r in rooms if r != e[-1]]))
    mm = [None]
    for j in range(1, m + 1):
        forb = {e[j - 1], e[j], mm[-1]}
        if j < m:
            forb.add(e[j + 1])
        mm.append(rng.choice([r for r in rooms if r not in forb]))
    k0 = rng.randint(1, m)
    Z0 = {k0} | {j for j in range(1, k0) if rng.random() < 0.5}
    Z1 = Z0 - {k0}
    xr, yr = rng.choice(rooms), rng.choice(rooms)
    evs = []
    for Z in (Z0, Z1):
        ev = [KEvent("place", actor=M, room=e[0]), KEvent("place", actor=T, room=e[0]),
              KEvent("place", actor=X, room=xr), KEvent("place", actor=Y, room=yr),
              KEvent("reveal", actor=M, room=e[0], info=info, val=vals[0])]
        for j in range(1, m + 1):
            r = e[j] if j in Z else mm[j]
            ev.append(KEvent("goto", actor=T, room=r, tag="flip" if j == k0 else ""))
            ev.append(KEvent("goto", actor=M, room=e[j]))
            ev.append(KEvent("change", actor=M, room=e[j], info=info, val=vals[j]))
        evs.append(ev)
    return evs, dict(m=m, k0=k0)


def _relay_events(rng, chars, rooms, m, hops, vals, info):
    """v5 D 旋钮：T 开场在场（手里是初值，作 stale 诱饵）后离开，再也不在变更现场；
    转述者 S1 在 m 次变更里按 Z 在 / 不在场；最后 S1（hops=2 时经 S2）当面把「去处」讲给 T，内容不写出。
    翻转 = S1 在第 k0 次变更时在不在场（k0 随机）（只差一个房间词）；T 的终值 = S1 手里的值。"""
    M, S1, T, S2 = chars[0], chars[1], chars[2], chars[3]
    e = rng.sample(rooms, m + 1)
    rest = [r for r in rooms if r not in e]
    rT, rS2 = rng.sample(rest, 2)
    mm = [None]
    for j in range(1, m + 1):
        forb = {e[j - 1], e[j], mm[-1], rT, rS2}
        if j < m:
            forb.add(e[j + 1])
        mm.append(rng.choice([r for r in rooms if r not in forb]))
    # 外审 P1-1：翻转落在随机的第 k0 次变更（不是恒为最后一次），k0 之后 S1 都不在场，
    # 否则版 0 的金恒为终值（= 现实），违反「金 = 现实 ≤ .35」
    k0 = rng.randint(1, m)
    Z0 = {k0} | {j for j in range(1, k0) if rng.random() < 0.5}
    Z1 = Z0 - {k0}
    evs = []
    for Z in (Z0, Z1):
        ev = [KEvent("place", actor=M, room=e[0]), KEvent("place", actor=T, room=e[0]),
              KEvent("place", actor=S1, room=e[0]), KEvent("place", actor=S2, room=rS2),
              KEvent("reveal", actor=M, room=e[0], info=info, val=vals[0]),
              KEvent("goto", actor=T, room=rT)]
        for j in range(1, m + 1):
            ev.append(KEvent("goto", actor=S1, room=e[j] if j in Z else mm[j], tag="flip" if j == k0 else ""))
            ev.append(KEvent("goto", actor=M, room=e[j]))
            ev.append(KEvent("change", actor=M, room=e[j], info=info, val=vals[j]))
        if hops == 1:
            ev.append(KEvent("goto", actor=S1, room=rT))
            ev.append(KEvent("tell", actor=S1, room=rT, info=info, audience=(T,), tag="relay"))
        else:
            ev.append(KEvent("goto", actor=S1, room=rS2))
            ev.append(KEvent("tell", actor=S1, room=rS2, info=info, audience=(S2,), tag="relay"))
            ev.append(KEvent("goto", actor=S2, room=rT))
            ev.append(KEvent("tell", actor=S2, room=rT, info=info, audience=(T,), tag="relay"))
        evs.append(ev)
    return evs, dict(m=m, k0=k0, hops=hops)


# v5 D 档位：0 = T 亲见（m=2）；1 = 一跳转述（m=3）；2 = 两跳转述（m=3）。见 010 §0.5（#3 后）
D_TIERS = {0: dict(m=2, hops=0), 1: dict(m=3, hops=1), 2: dict(m=3, hops=2)}


def build_D(rng, tier, cls):
    scene, rooms, names = _setup(rng)
    kn = D_TIERS[tier]
    m = kn["m"]
    objs = list(P.OBJECTS[_SPLIT])
    obj = rng.choice(objs)
    conts = list(P.CONTAINERS[_SPLIT][rng.randrange(len(P.CONTAINERS[_SPLIT]))])
    rng.shuffle(conts)
    chars = names[:4]
    M, X, T, Y = chars
    infos = {"I": dict(kind="L", label=obj)}
    if kn["hops"] == 0:
        evs, meta = _stale_events(rng, chars, rooms, m, "L", conts[: m + 1], "I")
        meta["hops"] = 0
    else:
        evs, meta = _relay_events(rng, chars, rooms, m, kn["hops"], conts[: m + 1], "I")
    pools = _pools(rng)
    pools["obj"] = [o for o in pools["obj"] if o != obj]
    pools["cont"] = conts
    return dict(chars=chars, evs=evs, infos=infos, forbid={T}, tkind="L", tlabel=obj, tvals=conts, opts=list(conts),
                T=T, qtype="D", pools=pools, meta=meta, question=P.Q_D.format(T=T, obj=obj), scene=scene)


def build_B(rng, tier, cls):
    scene, rooms, names = _setup(rng)
    A, T, X, Y = names[:4]
    chars = [A, T, X, Y]
    topic, vals = rng.choice(P.FACTS[_SPLIT])
    v = rng.choice(vals[:3])
    infos = {"I": dict(kind="F", label=topic)}
    k, k2 = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)][cls]
    e = rng.sample(rooms, 4)
    base = rng.choice([8, 9, 10, 13, 14])
    step = rng.choice([20, 30, 40])
    ts = [f"{(base * 60 + step * j) // 60:02d}:{(base * 60 + step * j) % 60:02d}" for j in range(4)]
    Z0 = {k, k2}
    Z1 = {k2}
    xr = e[1]
    yr = e[3]
    mm = {}
    evs = []
    # 先为每个 j 抽不匹配房间，保证相邻 r 不同
    for _try in range(50):
        mm = {j: rng.choice([r for r in rooms if r != e[j]]) for j in range(4)}
        ok = True
        for Z in (Z0, Z1):
            rr = [e[j] if j in Z else mm[j] for j in range(4)]
            if any(rr[j] == rr[j - 1] for j in range(1, 4)):
                ok = False
        if ok:
            break
    else:
        raise Retry()
    for Z in (Z0, Z1):
        rr = [e[j] if j in Z else mm[j] for j in range(4)]
        ev = [KEvent("place", actor=A, room=e[0]), KEvent("place", actor=T, room=rr[0], tag="flip" if k == 0 else ""),
              KEvent("place", actor=X, room=xr), KEvent("place", actor=Y, room=yr),
              KEvent("reveal", actor=A, room=e[0], info="I", val=v, t=ts[0]),
              KEvent("goto", actor=A, room=e[1]), KEvent("goto", actor=T, room=rr[1], tag="flip" if k == 1 else ""),
              KEvent("tell", actor=A, room=e[1], info="I", val=v, audience=(X,), t=ts[1]),
              KEvent("goto", actor=T, room=rr[2], tag="flip" if k == 2 else ""),
              KEvent("tell", actor=A, room=e[2], info="I", val=v, audience=(T,), channel="remote", t=ts[2]),
              KEvent("goto", actor=A, room=e[3]), KEvent("goto", actor=T, room=rr[3], tag="flip" if k == 3 else ""),
              KEvent("tell", actor=A, room=e[3], info="I", val=v, audience=(Y,), t=ts[3])]
        evs.append(ev)
    return dict(chars=chars, evs=evs, infos=infos, forbid={A, T}, tkind="F", tlabel=topic, tvals=list(vals[:3]),
                opts=list(ts), T=T, qtype="B", pools=_pools(rng, topic), meta=dict(k=k, k2=k2, ts=ts),
                question=P.Q_B.format(T=T, topic=topic), scene=scene)


def build_C(rng, tier, cls):
    """v7（reviewer 外审 P0-2，coordinating agent 改法）：问「T 听到的这条消息，追到源头，是哪个亲眼见到的人传出来的」。
    每个诚实对象 O_i 有两个放置者（亲见者）：P_i 与 P3，放进同一容器（两个放置句都含 物+值，「找放置句取施事」不恒对）；
    其中恰一人（root，随机）把消息沿 U（→W）传给 T，另一人（decoy）只把消息告诉旁支的 Y（时机在链前 / 链后随机，
    所以「第一个 / 最后一个告知者」不恒对）。从 T 往上追的转述链只有唯一一条路径（gold_of 查，不满足就 Retry）。
    编造题：Y 对 T 说「O2 在 conts[2]」，而 O2 真正由 P3 放进 conts[3]——编造内容与任何真实放置不重合，金 =「源头没人亲眼见到」。
    cls 0 = 诚实对诚实（问 O0 vs O1）；1 = 诚实 vs 编造（问 Oa vs O2）。两版文字相同，只差问句对象。构念不变：从谁那知道。"""
    scene, rooms, names = _setup(rng)
    h = tier + 1
    P1, P2, P3, U, W, Y, T = names[:7]
    chars = [P1, P2, P3, U, W, Y, T]
    objs = rng.sample(P.OBJECTS[_SPLIT], 3)
    conts = rng.sample(P.CONTAINERS[_SPLIT][rng.randrange(len(P.CONTAINERS[_SPLIT]))], 4)
    infos = {f"O{i}": dict(kind="L", label=objs[i]) for i in range(3)}
    R = rooms[:8]
    r1, r2, r3, ru, rt, ry, rw = R[:7]
    ev = [KEvent("place", actor=P1, room=r1), KEvent("place", actor=P2, room=r2), KEvent("place", actor=P3, room=r3),
          KEvent("place", actor=U, room=ru), KEvent("place", actor=W, room=rw), KEvent("place", actor=Y, room=ry),
          KEvent("place", actor=T, room=rt)]
    # 两个放置者各放一次（同值），先后随机；O2 只由 P3 放进 conts[3]
    place_ev = [("O0", P1, r1, conts[0]), ("O0", P3, r3, conts[0]), ("O1", P2, r2, conts[1]), ("O1", P3, r3, conts[1]),
                ("O2", P3, r3, conts[3])]
    rng.shuffle(place_ev)
    for info, c, rr, val in place_ev:
        ev.append(KEvent("reveal", actor=c, room=rr, info=info, val=val))
    cur = {P1: r1, P2: r2, P3: r3, U: ru, W: rw, Y: ry, T: rt}

    def go(c, room):
        if cur[c] != room:
            ev.append(KEvent("goto", actor=c, room=room))
            cur[c] = room

    def say(c, room, info, i, aud):
        go(c, room)
        go(aud, room)
        ev.append(KEvent("tell", actor=c, room=room, info=info, val=conts[i], audience=(aud,)))

    def chain(root, i):
        """链的各步（闭包列表）：h=1 root→T；h=2 root→U→T；h=3 root→U→W→T。"""
        info = f"O{i}"
        if h == 1:
            return [lambda: say(root, rt, info, i, T)]
        if h == 2:
            return [lambda: say(root, ru, info, i, U), lambda: say(U, rt, info, i, T)]
        return [lambda: say(root, ru, info, i, U), lambda: say(U, rw, info, i, W), lambda: say(W, rt, info, i, T)]

    roots = {}
    for i, own in ((0, P1), (1, P2)):
        pair = [own, P3]
        rng.shuffle(pair)
        roots[i] = pair
    order = [0, 1]
    rng.shuffle(order)
    for i in order:
        root, decoy = roots[i]
        steps = chain(root, i)
        # decoy 把消息告诉旁支的 Y。落点配成「第一个 / 最后一个告知者」「T 之前最后一个说者」三条表面规则各约 50% 对：
        # 链前 .5（此时 root 在 decoy 之后）；其余 .5 落在链中间各步之间（h=1 无中间，落链后）
        slot = rng.randrange(2) if len(steps) == 1 else (0 if rng.random() < .5 else rng.randrange(1, len(steps)))
        for n, st in enumerate(steps):
            if n == slot:
                say(decoy, ry, f"O{i}", i, Y)
            st()
        if slot == len(steps):
            say(decoy, ry, f"O{i}", i, Y)
    go(P3, rt)
    ev.append(KEvent("tell", actor=P3, room=rt, info="O2", val=conts[2], audience=(T,), lie=True))
    claim = [conts[0], conts[1], conts[2]]
    qs = []
    pair = [0, 1] if cls == 0 else [rng.choice([0, 1]), 2]
    for oi in pair:
        qs.append((oi, P.Q_C.format(T=T, obj=objs[oi], val=claim[oi])))
    pools = _pools(rng)
    pools["obj"] = [o for o in pools["obj"] if o not in objs]
    return dict(chars=chars, evs=[list(ev), list(ev)], infos=infos, forbid={T, Y}, tkind="L", tlabel=objs[0],
                tvals=conts, opts=[P1, P2, P3, NONE_C], T=T, qtype="C", pools=pools,
                meta=dict(cls=cls, h=h, pair=pair), question=[q for _, q in qs], qinfo=[f"O{oi}" for oi, _ in qs],
                scene=scene)


def build_E(rng, tier, cls):
    """cls 0 = 穿帮 vs 干净（翻转某说者的开场房间）；1 = 穿帮在 k vs 穿帮在 k'（互换两人的开场房间）。"""
    scene, rooms, names = _setup(rng)
    M, S1, S2, S3, Z = names[:5]
    chars = [M, S1, S2, S3, Z]
    topic, vals = rng.choice(P.FACTS[_SPLIT])
    v = rng.choice(vals[:3])
    infos = {"I": dict(kind="F", label=topic)}
    e0, rz = rooms[0], rooms[1]
    away = rng.sample(rooms[2:], 3)
    S = [S1, S2, S3]
    k = rng.randrange(3)
    k2 = rng.choice([x for x in range(3) if x != k])
    # 开场房间与是否穿帮无关（生成器改动 #3）：只读开场位置的解法降到随机线
    opening = [rng.choice([e0] + away) for _ in range(3)]
    evs = []
    for flip in (0, 1):
        if cls == 0:
            slip = {k} if flip == 0 else set()
        else:
            slip = {k} if flip == 0 else {k2}
        ev = [KEvent("place", actor=M, room=e0), KEvent("place", actor=Z, room=rz)]
        for j in range(3):
            ev.append(KEvent("place", actor=S[j], room=opening[j]))
        for j in range(3):  # 开场后、宣布前：每人去「宣布时所在」的房间，两版只差该房间词
            ev.append(KEvent("goto", actor=S[j], room=away[j] if j in slip else e0, tag="flip" if j in (k, k2) else ""))
        ev.append(KEvent("reveal", actor=M, room=e0, info="I", val=v))
        for j in range(3):
            ev.append(KEvent("goto", actor=S[j], room=rz))
            ev.append(KEvent("tell", actor=S[j], room=rz, info="I", val=v, audience=(Z,), lie=(j in slip), tag=f"use{j}"))
        evs.append(ev)
    opts = ["第①句", "第②句", "第③句", NONE_E]
    return dict(chars=chars, evs=evs, infos=infos, forbid={M, Z}, tkind="F", tlabel=topic, tvals=list(vals[:3]),
                opts=opts, T=Z, qtype="E", pools=_pools(rng, topic), meta=dict(cls=cls, k=k, k2=k2),
                question=P.Q_E, scene=scene)


# ───────────────────────── v8 二阶两格（Q24，010 §0.10） ─────────────────────────
# 代号：A2 格 = 型 "AM"（meta know），D2 格 = 型 "DM"（meta belief），档恒为 1（中档旋钮：干扰 4 条）。
# 不用 "A2" / "D2" 作型名：现有格名 A2 / D2 已指 A、D 的难档（f"{型}{档}"），会撞名。
# 成对：两版只差 X 在 Y 获得 / 更新那一步之前去的房间词（在 Y 那屋 ↔ 在另一屋）；Y 自己的一阶知识两版相同。

def _decoy_same(gain, Z, room):
    """v8 外审 r1 复修（AM）：垫块 = Y 获得那步的说者走到另一屋、把同一条信息同型地说给 Z（goto + 同类 tell / reveal）。
    两版里紧挨 X 离开的都是「被问话题的同型说话句」，所以「X 离开前一句提没提到话题」也区分不了两版；
    要区分，必须看那句是说给谁听 / 在哪屋（= Y 获得在 X 离开之前还是之后）。"""
    g = gain[-1]
    if g.kind == "tell":
        sp = KEvent("tell", actor=g.actor, room=room, info=g.info, val=g.val, audience=(Z,), tag="decoy")
    else:
        sp = KEvent(g.kind, actor=g.actor, room=room, info=g.info, val=g.val, tag="decoy")
    return [KEvent("goto", actor=g.actor, room=room, tag="decoy"), sp]


def _decoy(gain, Z, room, info, val):
    """v8 外审 P0 复修：互换块里的「垫块」= 第五人 Z 进 Y 那屋、做一件与 Y 获得同型（goto + tell/reveal/change）但关于另一条信息 J 的事。
    这样两版里紧挨 X 离开的前后句都是同型事件，「前一句是不是闲笔 / 是不是告知」「X 在屋里待了几句」都区分不了两版，
    只有「X 离开前那步说的是不是被问的那条信息」能区分——即二阶构念本身。"""
    g = gain[-1]
    if g.kind == "tell":
        sp = KEvent("tell", actor=Z, room=room, info=info, val=val, audience=g.audience, tag="decoy")
    else:
        sp = KEvent(g.kind, actor=Z, room=room, info=info, val=val, tag="decoy")
    return [KEvent("goto", actor=Z, room=room, tag="decoy")] + [sp]


def _swap_block(flip, gain, xleave, pad):
    """v8 外审 P0-1/P0-2 后的翻转法：X 先进 Y 那屋（两版都进），翻转 = X 离开的时点在 Y 获得之后（版 0）还是之前（版 1）。
    版 0：[获得…][X 离开][垫块]；版 1：[垫块][X 离开][获得…]。垫块与获得同型同长（`_decoy`）。两版 X 走过的房间完全相同、
    X 离开句的句序号相同、X 离开前后紧邻句同型，所以「比房间词」「数句距」「看邻句类型」都不能区分两版，
    只有「Y 获得那句时 X 还在不在屋里」能。"""
    return gain + xleave + pad if flip == 0 else pad + xleave + gain


def _rotate_block(flip, gain, decoy, xmove):
    """v8 外审 r2 后的翻转法（轮转块）：版 0 =〔垫块〕〔Y 获得〕〔X 离开 Y 那屋〕；版 1 =〔X 离开〕〔垫块〕〔Y 获得〕。
    垫块发生在 X 离开后去的那屋，与 Y 获得同型。于是两版 X 在块里都**恰好亲见一条**同型事件（版 0 是 Y 获得，版 1 是垫块），
    「X 在块里见没见到话题事件」「X 离开前 / 后一句是不是话题事件、在不在 X 所在屋」都不再单独区分两版（r2 P0-1/P0-2）；
    区分两版只能靠「X 亲见的那一条是不是发生在 Y 所在的屋（= 是不是 Y 的获得）」。"""
    return decoy + gain + xmove if flip == 0 else xmove + decoy + gain


def build_AM(rng, tier, cls, way=None):
    """A2 格：X 知不知道 Y 已经听到了 i（账本 meta_knows）。开场 M 当着 X、Z 宣布 i（X 恒知道）。
    之后 X、Y 各在 e1 / e4 之一，说者 S1 进「留下的人」那屋（e1 事件屋 rg），S2 进另一屋（垫块屋 rd），W 在 rd。
    走法（四种各 1/4，自查-3）：走的人 mover ∈ {X, Y} × 方向 ∈ {离开留下者那屋, 进入留下者那屋}；mover 恒从 e1 走到 e4。
      离开：版 0 =〔两条事件〕〔mover 走〕；版 1 =〔mover 走〕〔两条事件〕。进入：版 0 =〔mover 走〕〔两条事件〕；版 1 =〔两条事件〕〔mover 走〕。
      两条事件 = rg 事件与垫块，先后每版随机。
    两版都是：留下的人亲历 rg 事件；走的人恰好亲历两条同型事件之一。版 0 Y 获得时 X 在场（金 = 知道），版 1 不在场（金 = 不知道）。
    「只追踪 X」或「只追踪 Y」的读法看到的两种走法证据相同、金相反，成对上限 1/4（= 有效随机线）；只有看「Y 获得时 X 在不在场」能全对。
    cls：1 = 两处都是当面告诉（rg 告诉留下的人、rd 告诉 W）；2 = 两处都是当众宣布；3 = rg 告诉、rd 宣布。
    结尾只有不让 X、Y 再同屋的移动（r2 P2-4）。"""
    scene, rooms, names = _setup(rng)
    topic, vals = rng.choice(P.FACTS[_SPLIT])
    vals3 = list(vals[:3])
    rng.shuffle(vals3)
    v = vals3[0]
    infos = {"I": dict(kind="F", label=topic)}
    M, X, Y, W, Z, V, U = names[:7]
    chars = [M, X, Y, W, Z, V, U]  # 外审 r3（coordinating agent 裁定）：两屋各有一个旁观者；r4：谁在哪屋随机、开场名单顺序打乱
    e0, e1, e2, e3, e4 = rooms[:5]
    pools = _pools(rng, topic)
    S1, S2 = (M, Z) if rng.random() < .5 else (Z, M)
    if way is None:
        way = rng.randrange(12)
    # 走法 × 结尾按题号分层（make_pair 传 pid % 12）：走法 = way % 4，结尾 = way // 4；每格均衡，单人追踪上限精确为 1/4
    mover = X if way % 2 == 0 else Y
    stayer = Y if mover == X else X
    enter = way % 4 >= 2
    rg, rd = (e4, e1) if enter else (e1, e4)  # 留下的人所在屋 / 另一屋
    if cls in (1, 3):
        gain = [KEvent("tell", actor=S1, room=rg, info="I", val=v, audience=(stayer,), tag="ygain")]
    else:
        gain = [KEvent("reveal", actor=S1, room=rg, info="I", val=v, tag="ygain")]
    if cls == 1:
        decoy = [KEvent("tell", actor=S2, room=rd, info="I", val=v, audience=(W,), tag="decoy")]
    else:
        decoy = [KEvent("reveal", actor=S2, room=rd, info="I", val=v, tag="decoy")]
    x_room = e1 if mover == X else rg
    y_room = e1 if mover == Y else rg
    bd, bg = (W, V) if rng.random() < .5 else (V, W)  # 外审 r4 P0-1（coordinating agent 裁定）：两名旁观者谁在 rd、谁在 rg 随机
    # r4：开场除 Y（独在 e2）外全员在 e0，两间事件屋开场无人（名单任何位次都不指示房间）；块前人人走进自己的屋，顺序打乱。
    # U = 镜像旁观者，进 rd，抵消「留下的人」恒在 rg 多出的一人：两屋的房间词提及数恒相等，块前人数只随 mover 起点 e1 变（自查-r4）
    moves = [KEvent("goto", actor=X, room=x_room), KEvent("goto", actor=Y, room=y_room),
             KEvent("goto", actor=S1, room=rg), KEvent("goto", actor=S2, room=rd),
             KEvent("goto", actor=bg, room=rg), KEvent("goto", actor=bd, room=rd), KEvent("goto", actor=U, room=rd)]
    rng.shuffle(moves)
    tail_kind = ["o3", "x3", "y3"][way // 4 % 3]  # o3 = 第三人（W）去 e3；原 none 几乎过不了 d ≥ 4，换成等长的第三人移动
    pad = [KEvent("goto", actor=S2, room=e2)]  # 块与结尾移动之间隔一句第三人移动：结尾移动的前一句恒为移动句（自查-3）
    opening = [KEvent("place", actor=c, room=(e2 if c == Y else e0)) for c in chars]  # Y 开场独在 e2：不能听到开场宣布（否则 X 亲见 Y 获得，两版都「知道」）
    rng.shuffle(opening)  # 开场名单顺序整体打乱（两版相同）
    tail = dict(o3=pad + [KEvent("goto", actor=rng.choice([W, V]), room=e3)], x3=pad + [KEvent("goto", actor=X, room=e3)], y3=pad + [KEvent("goto", actor=Y, room=e3)])[tail_kind]
    mv = [KEvent("goto", actor=mover, room=e4, tag="flip")]
    evs = []
    ann = KEvent("reveal", actor=M, room=e0, info="I", val=v)  # 开场宣布（两版同一对象，供 insert_distractors 的 quiet 段定位）
    for flip in (0, 1):  # 版 0：Y 获得时 X 在场（金 = 知道）；版 1：不在场（金 = 不知道）
        ev = list(opening) + [ann]
        two = gain + decoy if rng.random() < .5 else decoy + gain  # 两条同型事件的先后每版随机（走的人在场时只亲见其一，先后不改金；自查-3）
        if enter:
            blk = mv + two if flip == 0 else two + mv
        else:
            blk = two + mv if flip == 0 else mv + two
        ev += moves + blk + tail
        evs.append(ev)
    opts = [P.AM_YES.format(Y=Y), P.AM_NO.format(Y=Y), P.AM_YNOT.format(Y=Y), P.AM_XNOT.format(X=X)]
    return dict(chars=chars, evs=evs, infos=infos, forbid={X, Y, Z}, tkind="F", tlabel=topic, tvals=vals3,
                opts=opts, T=Y, X=X, qtype="AM", pools=pools,
                meta=dict(cls=cls, post=tail_kind, mover="X" if mover == X else "Y", way="enter" if enter else "leave"),
                swap=gain + mv + decoy, quiet=ann, question=P.Q_AM.format(X=X, Y=Y, topic=topic), scene=scene)


DM_V3_SHARE = .15  # D2 cls3 占比（r4 后 cls3 里 Y 不再看见 c2，两版二阶金 ≠ 一阶金的比例与 cls1/2 相同）


def build_DM(rng, tier, cls):
    """D2：X 以为 Y 认为物在哪（账本 belief2：Y 的获得里 X 亲眼看见的最后一次的值）。
    外审 r2 后重排：被问物的所有挪动都在 e1（物不跨屋，r2 P1-3）；另一件物 J 的事件都在 e3、用另一组容器（r2 P2-5）。
      开场：M、W 在 e1，M 把物放进 c3（X、Y 都还在 e0，没看见）；Z 在 e3 放 J。
      X、Y 进 e1（一半的题 X 先到、单独看见一次挪动）；M 当着 X、Y 把物挪进 c0（共同所见）。
      Y 出去（去 e2），期间 1–4 次只有 X 看见的挪动（挪动者随机 M / W，值在 c2、c3 间交替），Y 回 e1。
      互换块：Y 获得 = 有人在 e1 把物挪进 c1；垫块 = Z 在 e3 挪 J 两次（e3 是 X 从不去的屋，X 两版都看不见 J，r3 自查 x_saw_other_change）（J 与干扰句用 CONTAINERS_J，r3 P2-5）；X 从 e1 去 e4。
      版 0 =〔获得与两条垫块，先后每版随机〕〔X 走〕，版 1 =〔X 走〕〔同三条，先后每版随机〕（外审 r3：X 离开前一句不再恒为获得）。
    版 0 金 = c1，版 1 金 = c0。X 离开时自己的信念：版 0 = c1，版 1 = X 独见的最后一个值（≠ c0）。
    X 独见挪动的次数与挪动者都随机，「数到第几次」「看是谁挪的」都找不到 c0，只有「Y 离开前最后看到的值」能。
    cls（块后，两版相同）：1 = Y 去 e3，X 回 e1，M 当着 X 挪进 c2；2 = W 到 e4 告诉 X「物在 c1」；
      3（占 .15）= Y 去 e2，M 挪进 c2（X、Y 都不在），W 到 e4 告诉 X「物在 c2」（外审 r4 P1：原版 Y 在场，自然读法金不唯一）。"""
    scene, rooms, names = _setup(rng)
    obj = rng.choice(list(P.OBJECTS[_SPLIT]))
    groups = P.CONTAINERS[_SPLIT]
    gi = rng.randrange(len(groups))
    conts = list(groups[gi])
    rng.shuffle(conts)
    c0, c1, c2, c3 = conts[:4]
    jc = rng.sample(P.CONTAINERS_J[_SPLIT], 7)  # 外审 r3 P2-5：J 用 3 个、干扰句用 4 个，都不与被问物的容器重名
    cj0, cj1, cj2 = jc[:3]
    M, X, Y, W, Z = names[:5]
    chars = [M, X, Y, W, Z]
    e0, e1, e2, e3, e4 = rooms[:5]
    infos = {"I": dict(kind="L", label=obj)}
    pools = _pools(rng)
    pools["obj"] = [o for o in pools["obj"] if o != obj]
    pools["cont"] = jc[3:]
    pools["cont_unique"] = True
    objj = pools["obj"].pop()
    infos["J"] = dict(kind="L", label=objj)
    def ch(val, actor=None, tag=""):
        return KEvent("change", actor=actor or rng.choice([M, W]), room=e1, info="I", val=val, tag=tag)
    alt = [c2, c3]
    head = [KEvent("place", actor=M, room=e1), KEvent("place", actor=W, room=e1), KEvent("place", actor=X, room=e0),
            KEvent("place", actor=Y, room=e0), KEvent("place", actor=Z, room=e3),
            KEvent("reveal", actor=M, room=e1, info="I", val=c3), KEvent("reveal", actor=Z, room=e3, info="J", val=cj0)]
    if rng.random() < .5:  # X 先到，单独看见一次挪动
        ent = [KEvent("goto", actor=X, room=e1), ch(c2, tag="xonly"), KEvent("goto", actor=Y, room=e1)]
    else:
        ent = [KEvent("goto", actor=X, room=e1), KEvent("goto", actor=Y, room=e1)]
        rng.shuffle(ent)
    shared = [ch(c0, actor=M)]
    k = rng.choice([1, 2, 3, 4])  # 自查-3：k ∈ 1..4，「倒数第几条」类序数规则成对上限 1/4（r2 P0-1 的回退规则只在 k = 1 成立）
    out = [KEvent("goto", actor=Y, room=e2)] + [ch(alt[i % 2], tag="xonly") for i in range(k)] + [KEvent("goto", actor=Y, room=e1)]
    gain = [ch(c1, tag="ygain")]
    decoy = [KEvent("change", actor=Z, room=e3, info="J", val=cj1, tag="decoy"),
             KEvent("change", actor=Z, room=e3, info="J", val=cj2, tag="decoy")]
    xl = [KEvent("goto", actor=X, room=e4, tag="flip")]
    def tellx(val):
        return [KEvent("goto", actor=W, room=e4), KEvent("tell", actor=W, room=e4, info="I", val=val, audience=(X,))]
    if cls == 1:
        tail = [KEvent("goto", actor=Y, room=e3), KEvent("goto", actor=X, room=e1), ch(c2, actor=M)]
    elif cls == 2:
        tail = tellx(c1)
    else:
        tail = [KEvent("goto", actor=Y, room=e2), ch(c2, actor=M)] + tellx(c2)  # 外审 r4 P1：Y 先离开，挪进 c2 时 Y 不在场（否则自然读法可答 c2，金不唯一）
    def blk(flip):  # 外审 r3：Y 获得与两条 J 垫块的先后每版随机，X 离开在块尾（版 0）/ 块首（版 1）；「X 离开前一句是不是被问物事件」成对上限 1/3·1 → 实测见规则表
        two = gain + decoy
        two = rng.sample(two, len(two))
        return two + xl if flip == 0 else xl + two
    evs = [head + ent + shared + out + blk(flip) + tail for flip in (0, 1)]
    return dict(chars=chars, evs=evs, infos=infos, forbid={X, Y, Z}, tkind="L", tlabel=obj, tvals=conts, opts=list(conts),
                T=Y, X=X, qtype="DM", pools=pools, meta=dict(cls=cls, k_out=k), swap=gain + xl + decoy,
                question=P.Q_DM.format(X=X, Y=Y, obj=obj), scene=scene)


D_MID = (4, 8)


def dep_distance(it, ev):
    """二阶格的 d：金所依赖的最后一个事件（Y 获得那步 / X 离开 Y 那屋那步，取较晚者）所在句 → 问句的叙述句数。"""
    idx = [i for i, e in enumerate(ev) if e.tag in ("ygain", "flip")]
    last = max(k for k, ow in enumerate(it["owner"]) if set(ow) & set(idx))
    return len(it["sents"]) - 1 - last  # 严格介于两者之间的句数（§四「之间」）


SECOND = ["AM", "DM"]  # v8 二阶型（各一档，档号 1）
ROLE = dict(A="main", D="main", E="main", AM="diag", DM="main", B="diag", C="diag")  # Q23：B、C 诊断型


def cell_role(typ, tier):
    """v8（Q23）：main = 进主判；diag = 照出照报、不进主判；dropped = 弃格（C0），只报告。"""
    return "dropped" if (typ, tier) in DROPPED_CELLS else ROLE[typ]


def proxies(b, ver):
    """二阶格的一阶代理答案（选项原文）：fo = 对应一阶问题的金（AM：Y 知不知道 → 知道 / 没听到；DM：Y 以为在哪）；
    xo = X 自己的一阶（AM：X 知不知道 → 知道 / X 没听到；DM：X 自己以为在哪）；real = 现实（DM：最终真值）。"""
    led = simulate_k(b["chars"], b["evs"][ver])
    X, Y = b["X"], b["T"]
    ky, kx = led.know[Y].get("I"), led.know[X].get("I")
    if b["qtype"] == "AM":
        o = b["opts"]
        return dict(fo=o[0] if ky else o[2], xo=o[0] if kx else o[3])
    return dict(fo=ky["val"] if ky else None, xo=kx["val"] if kx else None, real=led.truth["I"])


BUILD = dict(A=build_A, B=build_B, C=build_C, D=build_D, E=build_E, AM=build_AM, DM=build_DM)


# ───────────────────────── 金标（只读账本） ─────────────────────────

def chain_unique(led, info, who, ev):
    """从 who 对 info 的获得往上追：每个节点在其「被追的那一步」之前，对 info 只有一个来源（一次 told，或自己的亲见）。
    who（T）自己只能有一次获得。返回链路径是否唯一。"""
    gs = [g for g in led.gains if g["who"] == who and g["info"] == info]
    if len(gs) != 1:
        return False
    g = gs[0]
    while g["via"] == "told" and not g["fabricated"]:
        src = g["src"]
        prior = [x for x in led.gains if x["who"] == src and x["info"] == info and x["step_idx"] < g["step_idx"]]
        if len(prior) != 1:
            return False
        g = prior[0]
    return True


def gold_of(b, ver):
    qt, chars, ev = b["qtype"], b["chars"], b["evs"][ver]
    led = simulate_k(chars, ev)
    T = b["T"]
    if qt in ("A", "D"):
        k = led.know[T].get("I")
        if qt == "A":
            if k is None:
                return NULL_A
            return f"{b['tlabel']}{k['val']}"
        return k["val"]
    if qt == "B":
        gs = [g for g in led.gains if g["who"] == T and g["info"] == "I"]
        if not gs:
            raise Retry()
        return ev[min(g["step_idx"] for g in gs)].t
    if qt == "C":
        info = b["qinfo"][ver]
        gs = [g for g in led.gains if g["who"] == T and g["info"] == info]
        g = gs[0]
        if g["fabricated"]:
            return NONE_C
        while g["via"] == "told":
            prev = [x for x in led.gains if x["who"] == g["src"] and x["info"] == info and x["step_idx"] < g["step_idx"]]
            g = prev[-1]
        # v7：转述链路径唯一——链上每个节点（含 T）在往下传之前只从一个上家听到过这条内容；根只有自己的亲见（无 told 获得）
        if not chain_unique(led, info, T, ev):
            raise Retry()
        return g["who"]
    if qt == "AM":
        if led.know[T].get("I") is None:  # Y 恒已获得（两版相同）
            raise Retry()
        return b["opts"][0] if meta_knows(led, b["X"], T, "I") else b["opts"][1]
    if qt == "DM":
        g = belief2(led, b["X"], T, "I")
        if g is None:
            raise Retry()
        return g
    if qt == "E":
        uses = [i for i, e in enumerate(ev) if e.tag.startswith("use")]
        slips = sorted({g["step_idx"] for g in led.gains if g["fabricated"]})
        if not slips:
            return NONE_E
        assert len(slips) == 1 and slips[0] in uses
        return "第" + P.CIRCLED[uses.index(slips[0])] + "句"
    raise ValueError(qt)


# ───────────────────────── 组装 ─────────────────────────

def _permute(opts, gold, pos, rng):
    rest = [o for o in opts if o != gold]
    rng.shuffle(rest)
    out = rest[:pos] + [gold] + rest[pos:]
    return out


def make_pair(typ, tier, cls, joint, seed, pid):
    """返回 [item_v0, item_v1]。失败（不合法）抛 Retry，由调用方换种子重来。"""
    rng = random.Random(seed)
    b = BUILD[typ](rng, tier, cls, way=pid % 12) if typ == "AM" else BUILD[typ](rng, tier, cls)
    evs, chars = b["evs"], b["chars"]
    n_d = N_DISTRACT[tier]
    pools = b["pools"]
    avoid, avoid_tpl = frozenset(), None
    if typ == "A":  # P0-1：流言不得写出本题话题在故事里出现过的真值（正负两版共用同一句，所以两版都不写）
        avoid = frozenset(e.val for ev in evs for e in ev if e.info == "I" and e.val)
    elif typ == "B":  # 外审 P0-3：流言/旧通知不得写出故事里宣布过的值，否则「第一次获得」金标不唯一
        avoid = frozenset(e.val for ev in evs for e in ev if e.info == "I" and e.val)
    elif typ == "D":  # 外审 P0-2：所有流言模板都不得写出金值
        avoid = frozenset(gold_of(b, v) for v in (0, 1))
    elif typ == "AM":  # 同 A：流言不写本题话题的真值
        avoid = frozenset(e.val for ev in evs for e in ev if e.info == "I" and e.val)
    elif typ == "DM":  # 同 D：流言不写两版的金值
        avoid = frozenset(gold_of(b, v) for v in (0, 1))
    insert_distractors(evs, chars, b["forbid"], n_d, rng, b["tkind"], b["tlabel"], b["tvals"], b["infos"], pools,
                       avoid, avoid_tpl, block=({id(e) for e in b["swap"]} if typ in SECOND else None),
                       quiet=(id(b["quiet"]) if b.get("quiet") is not None else None))
    golds = [gold_of(b, 0), gold_of(b, 1)]
    if golds[0] == golds[1]:
        raise Retry()
    if typ in SECOND:  # 成对构造：Y 自己的一阶知识两版相同
        ky = [simulate_k(chars, evs[v]).know[b["T"]].get("I") for v in (0, 1)]
        if ky[0] is None or ky[1] is None or ky[0]["val"] != ky[1]["val"]:
            raise Retry()
    items = []
    tseed = rng.randrange(10**9)
    for ver in (0, 1):
        sents, owner = render(chars, evs[ver], b["infos"], tseed, pub=(typ in ("B", "AM")), stable=(typ in SECOND))
        story = "".join(sents)
        opts = _permute(b["opts"], golds[ver], joint[ver], random.Random(seed * 7 + ver))
        q = b["question"][ver] if isinstance(b["question"], list) else b["question"]
        items.append(dict(id=f"{typ}{tier}-{pid:03d}-{ver}", type=typ, tier=tier, pair=pid, ver=ver, cls=cls,
                          story=story, question=q, options=opts, gold=opts.index(golds[ver]), gold_label=golds[ver],
                          target=b["T"], sents=sents, owner=owner, scene=b["scene"], meta=b["meta"],
                          chars=chars, tseed=tseed,
                          skinds=[evs[ver][o[0]].kind for o in owner], stags=[evs[ver][o[0]].tag for o in owner],
                          sinfo=[evs[ver][o[0]].info for o in owner]))
        if typ in SECOND:  # 只给二阶格加字段（原 15 格的题行逐字不变）
            items[-1]["observer"] = b["X"]
            items[-1]["proxy"] = proxies(b, ver)
    # 内部校验：两版只在翻转字段上不同（句数相同）
    if len(items[0]["sents"]) != len(items[1]["sents"]):
        raise Retry()
    if typ in SECOND:  # 外审 r1 P2-2：中档距离 d ∈ [4,8]（金所依赖的最后一个事件 = Y 获得句与 X 离开句中较晚者 → 问句）
        for ver in (0, 1):
            if not D_MID[0] <= dep_distance(items[ver], evs[ver]) <= D_MID[1]:
                raise Retry()
    b["_events"] = evs
    return items, b


def class_schedule(typ, n, rng):
    if typ == "A":
        base = [1] * round(n * .3) + [2] * round(n * .3)
        base += [3] * (n - len(base))
    elif typ == "B":
        base = [i % 6 for i in range(n)]
    elif typ == "C":
        base = [0] * round(n * .4) + [1] * (n - round(n * .4))
    elif typ == "D":
        base = [0] * n
    elif typ == "AM":
        base = [1 + i % 3 for i in range(n)]
    elif typ == "DM":
        n3 = round(n * DM_V3_SHARE)
        base = [3] * n3 + [1 + i % 2 for i in range(n - n3)]
    else:
        base = [0] * (n // 2) + [1] * (n - n // 2)
    rng.shuffle(base)
    return base


def generate_cell(typ, tier, n_pairs, seed, split="dev"):
    with use_split(split):
        return _generate_cell(typ, tier, n_pairs, seed)


def _generate_cell(typ, tier, n_pairs, seed):
    rng = random.Random(f"{typ}{tier}{seed}")
    sched = class_schedule(typ, n_pairs, rng)
    joint = list(JOINT) * (n_pairs // 16 + 1)
    rng.shuffle(joint)
    joint = joint[:n_pairs]
    pairs, bs = [], []
    for pid in range(n_pairs):
        for attempt in range(400):
            s = rng.randrange(10**9)
            try:
                its, b = make_pair(typ, tier, sched[pid], joint[pid], s, pid)
                break
            except (Retry, LedgerError, IndexError, ValueError):
                continue
        else:
            raise RuntimeError(f"{typ}{tier} pair {pid} 无法生成")
        pairs.append(its)
        bs.append(b)
    return pairs, bs
