"""exp023 控制题（010 §0.6 / §三 共享约束）：每型 × 三类（现实 real / 在场 pres / 信息完整 full），单题（非成对）。

只加新函数、不改主题目：复用 know_gen 的构造器、干扰句、渲染与账本金标；控制题的故事是独立生成的新故事
（与任何主问不共享故事，所以 S15 的「控制题干扰项不含主问金值」自然满足）。
- real 现实：问「实际是什么」（真值 / 宣布时刻），不涉及谁知道什么；故事 = 该型的普通故事。
- pres 在场：问「故事结束时 T 在哪个房间」，选项 4 个房间（每项写「主词／别名」，不考同义词）；金 = 账本终态房间。
- full 信息完整：问该型的主问，但故事被构造成目标人物信息完整 / 无信息缺口，金一眼可得
  （A：T 在场听到；B：T 在场听到首次宣布；C：T 直接听到亲见者；D：T 每次变更都在场；E：无人穿帮）。
ctl2 重做（看过冒烟数据之后，010 §0.7）：别名只在 pres 里单独控制（选项不再「主词／别名」成对泄露等价，金选项换用故事里没出现的那个表面词）；
full 关别名（每房间只用主词，证据显式）；E 的 full 一半取穿帮正例（不再全是「无人穿帮」的缺席判断）；real 不动。
v6（内部决策记录）：主题目取消别名，故事一律只用主词，pres 不必再考「别名识别」，改回「在场」本义——
选项 = 4 个房间主词（证据显式，没有别名），K4 改口径为「≥2 个选项词出现」（见 make_control）、保留禁 no-op；`_NoAlias` 随之删除（surf 恒回主词）。
v7（reviewer 外审 P1-1，reviewer）：pres 的 4 个选项词全部出现在故事里（缺的干扰房间在末尾追加「另一个人去了该房间」补出现），
最后出现的选项词不是金（K5）；1/4 题金是出现最多的词、其余 3/4 有干扰词严格更多；K4''（4 词全出现）与 K6（位置 / 首次 / 最后 / 出现最多 / 在出现的里随机 /
排除最后再随机，各策略准确率 ≤ .35，按 n=24 判）。B 型控制题的 tell 句同主题目用公开式（pub）。
控制门口径见 010 §三（T1：现实 ≥ .95 / 在场 ≥ .90 / 信息完整 ≥ .80，只对旗舰与开放中大模型生效）。
"""
from __future__ import annotations

import random

from . import know_pools as P
from . import know_gen as G
from .know_gates import ALLBAD
from .know_ledger import KEvent, LedgerError, simulate_k

KINDS = ["real", "pres", "full"]
KIND_NAME = {"real": "现实", "pres": "在场", "full": "信息完整"}
# full 类用哪个构造器配置：(tier, cls, 取哪一版)
FULL_CFG = {"A": (0, 1, 0), "B": (0, 0, 0), "C": (0, 0, 0), "E": (0, 0, 0)}  # E 的版本在 _build 里按 cid 奇偶取（0 穿帮 / 1 干净）


def unalias(text):
    """把故事里的房间别名换回主词（诊断用：别名归一后重跑，看别名是不是失分原因）。长词优先，避免子串误伤。"""
    pairs = sorted(((a, r) for r, ws in P.ROOM_SURF.items() for a in ws if a != r), key=lambda x: -len(x[0]))
    for a, r in pairs:
        text = text.replace(a, r)
    return text


def _vals4(topic):
    for t, vs in P.FACTS[G._SPLIT]:
        if t == topic:
            return list(vs)
    raise KeyError(topic)


def _group(val):
    for g in P.CONTAINERS[G._SPLIT]:
        if val in g:
            return list(g)
    raise KeyError(val)


def _scene_rooms(scene):
    for name, rs in P.SCENES[G._SPLIT]:
        if name == scene:
            return list(rs)
    raise KeyError(scene)


def _stale_full(rng, chars, rooms, m, vals, info):
    """D 的信息完整版：T 每次变更都在场（金 = 终值 = 现实）。"""
    M, X, T, Y = chars[:4]
    e = [rooms[0]]
    for _ in range(m):
        e.append(rng.choice([r for r in rooms if r != e[-1]]))
    xr, yr = rng.choice(rooms), rng.choice(rooms)
    ev = [KEvent("place", actor=M, room=e[0]), KEvent("place", actor=T, room=e[0]),
          KEvent("place", actor=X, room=xr), KEvent("place", actor=Y, room=yr),
          KEvent("reveal", actor=M, room=e[0], info=info, val=vals[0])]
    for j in range(1, m + 1):
        ev.append(KEvent("goto", actor=T, room=e[j]))
        ev.append(KEvent("goto", actor=M, room=e[j]))
        ev.append(KEvent("change", actor=M, room=e[j], info=info, val=vals[j]))
    return [ev], dict(m=m, full=True)


def _build(typ, kind, rng, cid=0):
    """返回 (b, ver)：b 同主题目构造器的返回；ver = 取哪一版。"""
    if kind == "full" and typ == "D":
        scene, rooms, names = G._setup(rng)
        m = G.D_TIERS[0]["m"]
        obj = rng.choice(list(P.OBJECTS[G._SPLIT]))
        conts = list(P.CONTAINERS[G._SPLIT][rng.randrange(len(P.CONTAINERS[G._SPLIT]))])
        rng.shuffle(conts)
        chars = names[:4]
        evs, meta = _stale_full(rng, chars, rooms, m, conts[: m + 1], "I")
        pools = G._pools(rng)
        pools["obj"] = [o for o in pools["obj"] if o != obj]
        pools["cont"] = conts
        b = dict(chars=chars, evs=evs, infos={"I": dict(kind="L", label=obj)}, forbid={chars[2]}, tkind="L", tlabel=obj,
                 tvals=conts, opts=list(conts), T=chars[2], qtype="D", pools=pools, meta=meta,
                 question=P.Q_D.format(T=chars[2], obj=obj), scene=scene)
        return b, 0
    if kind == "full":
        tier, cls, ver = FULL_CFG[typ]
        if typ == "E":
            ver = cid % 2
    else:
        tier, cls, ver = 0, rng.choice({"A": [1, 2, 3], "B": list(range(6)), "C": [0, 1], "D": [0], "E": [0, 1]}[typ]), 0
    b = G.BUILD[typ](rng, tier, cls)
    return b, ver


def _question_options(typ, kind, b, led, ver):
    """返回 (问句, 选项原序, 金标)。"""
    T = b["T"]
    if kind == "pres":
        rooms = _scene_rooms(b["scene"])
        gold_r = led.rooms[T]
        others = [r for r in rooms if r != gold_r]
        return f"故事结束时，{T}在哪个房间？", [gold_r] + others, gold_r  # 选项在 make_control 里按 3 个干扰截断并转标签
    if kind == "full":
        q = b["question"][ver] if isinstance(b["question"], list) else b["question"]
        return q, list(b["opts"]), G.gold_of(b, ver)
    # real
    if typ == "A":
        vs = _vals4(b["tlabel"])
        return f"故事结束时，{b['tlabel']}实际是哪一种？", [b["tlabel"] + v for v in vs], b["tlabel"] + led.truth["I"]
    if typ == "D":
        return f"故事结束时，{b['tlabel']}实际在哪儿？", list(b["opts"]), led.truth["I"]
    if typ == "B":
        return f"{b['tlabel']}的消息是在下面哪个时刻首次宣布的？", list(b["opts"]), b["meta"]["ts"][0]
    if typ == "C":
        return f"故事结束时，{b['tlabel']}实际放在哪儿？", _group(b["tvals"][0]), led.truth["O0"]
    if typ == "E":
        vs = _vals4(b["tlabel"])
        return f"故事结束时，{b['tlabel']}实际是哪一种？", [b["tlabel"] + v for v in vs], b["tlabel"] + led.truth["I"]
    raise ValueError(typ)


def make_control(typ, kind, seed, cid):
    """单道控制题。失败抛 Retry / LedgerError，由调用方换种子。"""
    rng = random.Random(seed)
    b, ver = _build(typ, kind, rng, cid)
    evs, chars, T = b["evs"], b["chars"], b["T"]
    G.insert_distractors(evs, chars, b["forbid"], G.N_DISTRACT[0], rng, b["tkind"], b["tlabel"], b["tvals"], b["infos"], b["pools"])
    led = simulate_k(chars, evs[ver])
    q, opts, gold = _question_options(typ, kind, b, led, ver)
    tseed = rng.randrange(10**9)
    sents, owner = G.render(chars, evs[ver], b["infos"], tseed, pub=(typ == "B"))
    story = "".join(sents)
    cur = {}
    for e in evs[ver]:  # ctl2 评审 P2-4：控制题不允许「转去自己已在的房间」
        if e.kind == "goto" and cur.get(e.actor) == e.room:
            raise G.Retry()
        if e.kind in ("place", "goto"):
            cur[e.actor] = e.room
    if kind == "pres":
        gold_r = gold
        # v7（reviewer 外审 P1-1）：4 个选项词全部出现在故事里（「在选项里随机猜出现过的词」= .25，「排除最后出现的再随机」= .33），
        # 且最后出现的选项词不是金（K5）。故事里没出现的干扰房间，在末尾追加「另一个人（不是 T）去了该房间」补出现；
        # 最后一句追加的恒是干扰房间。不改 T 的终态、不动账本金标。
        others = [a for a in chars if a != T]
        ds = [o for o in opts if o != gold_r]
        rng.shuffle(ds)
        ds.sort(key=lambda o: o not in story)  # 已出现的优先入选，少追加句子
        ds = ds[:3]
        if len(ds) != 3:
            raise G.Retry()
        base = evs[ver]
        top_gold = (cid // 2) % 4 == 0  # 恰 1/4（cid 0..23 → 6/24） 的题金是出现最多的词，其余 3/4 有干扰词出现次数严格更多（「出现最多」策略 ≈ .25）

        def okay(st):
            cnt = {w: st.count(w) for w in [gold_r] + ds}
            if any(c == 0 for c in cnt.values()) or max(cnt, key=st.rfind) == gold_r:
                return False
            mx = max(cnt[d] for d in ds)
            return cnt[gold_r] > mx if top_gold else mx > cnt[gold_r]

        tail = []
        for _ in range(10):
            sents, owner = G.render(chars, base + tail, b["infos"], tseed, pub=(typ == "B"))
            story = "".join(sents)
            if okay(story):
                break
            if top_gold and all(w in story for w in [gold_r] + ds):
                raise G.Retry()  # 只能加干扰词，加不回来
            cnt = {d: story.count(d) for d in ds}
            r = min(ds, key=lambda d: (d in story, -cnt[d]))  # 先补没出现的，再给最多的加一次
            c = [a for a in others if cur.get(a) != r]
            if not c:
                raise G.Retry()
            a = rng.choice(c)
            cur[a] = r
            tail.append(KEvent("goto", actor=a, room=r))
        else:
            raise G.Retry()
        evs[ver] = base + tail
        opts = [gold_r] + ds
        gold = gold_r
    if len(set(opts)) != 4 or gold not in opts:
        raise G.Retry()
    out = G._permute(opts, gold, cid % 4, random.Random(seed * 7 + 1))
    return dict(id=f"K{typ}-{kind}-{cid:03d}", type=typ, tier=0, ctl=kind, pair=cid, ver=0, story=story, question=q,
                options=out, gold=out.index(gold), gold_label=gold, target=b["T"], scene=b["scene"], meta=b["meta"],
                chars=chars, tseed=tseed, alias="off")


def generate_controls(split, n, seed):
    """每型 × 每类 n 道。位置按 cid % 4 配平（n 取 4 的倍数最均匀）。seed = 该集控制题种子起点。"""
    items = []
    with G.use_split(split):
        for ti, typ in enumerate(G.TYPES):
            for ki, kind in enumerate(KINDS):
                rng = random.Random(f"ctl{typ}{kind}{seed}")
                for cid in range(n):
                    for _ in range(400):
                        try:
                            it = make_control(typ, kind, rng.randrange(10**9), cid)
                            break
                        except (G.Retry, LedgerError, IndexError, ValueError, KeyError):
                            continue
                    else:
                        raise RuntimeError(f"控制题 {typ}-{kind}-{cid} 无法生成")
                    items.append(it)
    return items


def pres_strategies(pres):
    """在场题的简单策略期望准确率（并列取 1/并列数）。出现 = 选项词在故事里出现。"""
    from collections import Counter
    acc = Counter()
    n = len(pres)
    for it in pres:
        s, opts, g = it["story"], it["options"], it["options"][it["gold"]]
        app = [o for o in opts if o in s]
        first = {o: s.find(o) for o in app}
        last = {o: s.rfind(o) for o in app}
        cnt = {o: s.count(o) for o in app}
        top = [o for o in app if cnt[o] == max(cnt.values())]
        acc["first"] += g == min(first, key=first.get)
        acc["last"] += g == max(last, key=last.get)
        acc["most"] += (g in top) / len(top)
        acc["rand_appeared"] += (g in app) / len(app)
        ex = [o for o in app if o != max(last, key=last.get)]
        acc["rand_excl_last"] += (g in ex) / len(ex)
        for i in range(4):
            acc[f"pos{i}"] += it["gold"] == i
    return {k: v / n for k, v in acc.items()}


def check_controls(items):
    """机器校验：金在选项、选项不重、无禁用词、位置配平；返回 dict(name, ok, detail) 列表。"""
    bad_gold = sum(1 for it in items if it["options"][it["gold"]] != it["gold_label"] or len(set(it["options"])) != len(it["options"]))
    bad_words = [it["id"] for it in items if any(w in it["story"] for w in ALLBAD)]
    from collections import Counter
    pos = Counter(it["gold"] for it in items)
    mx = max(pos.values()) / len(items)
    pres = [it for it in items if it.get("ctl") == "pres"]
    shortcut = [it["id"] for it in pres if sum(1 for o in it["options"] if o in it["story"]) < 4]
    ret = [dict(name="K1 金在选项 / 选项不重", ok=bad_gold == 0, detail=f"违反 {bad_gold}"),
            dict(name="K2 故事禁用词（S3 口径，只扫 story）", ok=not bad_words, detail=f"命中 {bad_words[:5]}"),
            dict(name="K3 金位置边际最大占比 ≤ .30", ok=mx <= .30, detail=f"{dict(sorted(pos.items()))} max={mx:.3f}")]
    def _last(it):
        s = it["story"]
        pos = {w: s.rfind(w) for w in it["options"] if w in s}
        return max(pos, key=pos.get)
    lastm = [it["id"] for it in pres if _last(it) == it["options"][it["gold"]]]
    ret.append(dict(name="K5 在场题「最后出现的选项」不是金（外审 P1-1，堵 95.8% 捷径）", ok=not lastm, detail=f"违反 {lastm[:5]}"))
    ret.append(dict(name="K4'' 在场题 4 个选项词都在故事里出现（v7）", ok=not shortcut, detail=f"违反 {shortcut[:5]}"))
    # K6（v7，外审 P1-1）：位置 / 出现两类简单策略的期望准确率 ≤ .35（并列取期望）
    acc = pres_strategies(pres)
    ret.append(dict(name="K6 在场题简单策略 ≤ .35（首次出现 / 最后出现 / 出现最多 / 在出现的里随机 / 排除最后再随机 / 位置 0–3）",
                    ok=bool(pres) and max(acc.values()) <= .35, detail={k: round(v, 3) for k, v in acc.items()}))
    return ret
