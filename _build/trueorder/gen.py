"""exp011 生成器（账本）：先生成结构化事件序列，逐层「过滤式」算各层视图（一层一遍，后层用前层的状态时间线），不读文本。
回放器见 replay.py（不共享代码，只共享 vocab.json）。成对：x/y 只交换相邻两句——一句是某人开门进出（所有人都知道），
另一句是另一人在走廊贴上/离开玻璃（只有走廊里的人知道）。交换只改变「进出的人是否知道那人在偷看」这一条二阶感知事实。
本文件只出候选与账本；「真 n 阶」判定与捷径门在 rules.py / build_set.py。"""
import json, random
from pathlib import Path

HERE = Path(__file__).parent
V = json.load(open(HERE / "vocab.json"))
TP = {t["id"]: t for t in V["templates"]}
NAMES = "林晓 何平 秦雨 唐宁 许安 邓佳 韩松 曹敏 彭飞 曾琳 罗杰 梁欢 陆远 方圆 蒋云 沈博 苏然 魏洁 钟毅 汤嘉 杜鹃 范涛 崔颖 姚凯 谭莉 贾斌 夏阳 文静 石磊 龙飞".split()
SCENES = [("客厅", ["遥控器", "眼镜", "糖果"], ["茶几抽屉", "电视柜", "收纳篮", "鞋盒", "储物箱"]),
          ("教室", ["粉笔", "作业本", "哨子"], ["讲台抽屉", "储物柜", "书包", "纸盒", "铁皮柜"]),
          ("办公室", ["印章", "门卡", "订书机"], ["文件柜", "抽屉", "纸箱", "保险箱", "收纳盒"])]
NEUTRAL = ["n_water", "n_watch", "n_collar"]
SEES_ROOM = {"R", "HP"}
IN_H = {"H", "HP"}


# ---------- 账本 ----------
def timeline_actual(ev, people):
    """真实状态时间线：before[i][p] = 事件 i 发生前 p 的状态。"""
    st = {p: "R" for p in people}
    before = []
    for e in ev:
        before.append(dict(st))
        if e["kind"] == "act" and TP[e["tid"]]["to"]:
            st[e["actor"]] = TP[e["tid"]]["to"]
    return before


def can_perceive(state, e, who):
    if e["actor"] == who:
        return True
    if e["kind"] in ("place", "move"):
        return state in SEES_ROOM
    vt = TP[e["tid"]]["visible_to"]
    return {"all": True, "room": state in SEES_ROOM, "corridor": state in IN_H}[vt]


def next_layer(ev, people, prev_in, prev_before, who):
    """由第 k-1 层（prev_in：该层收到的事件下标集合；prev_before：该层的状态时间线）算第 k 层（主角 who）。"""
    st = {p: "R" for p in people}
    inn, before = set(), []
    for i, e in enumerate(ev):
        before.append(dict(st))
        if i not in prev_in:
            continue
        if not can_perceive(prev_before[i][who], e, who):
            continue
        inn.add(i)
        if e["kind"] == "act":
            to = TP[e["tid"]]["to"]
            if to:
                st[e["actor"]] = to
            if TP[e["tid"]]["arrive_H"] and e["actor"] == who:
                for q in people:
                    if q != who and prev_before[i][q] in IN_H:
                        st[q] = prev_before[i][q]
    return inn, before


def layers(ev, people, chain):
    """返回各层（0..K）收到的事件集合。第 0 层 = 全部事件 + 真实时间线。"""
    ins = [set(range(len(ev)))]
    bef = [timeline_actual(ev, people)]
    for who in chain:
        a, b = next_layer(ev, people, ins[-1], bef[-1], who)
        ins.append(a); bef.append(b)
    return ins


def last_dest(ev, idxs):
    ms = [i for i in sorted(idxs) if ev[i]["kind"] in ("place", "move")]
    return (ev[ms[-1]]["dest"], ms[-1]) if ms else (None, None)


def ledger(ev, people, chain):
    ins = layers(ev, people, chain)
    out = [last_dest(ev, s) for s in ins]
    return dict(golds=[d for d, _ in out], supports=[i for _, i in out], ins=ins)


# ---------- 随机事件序列 ----------
def random_events(rng, n, z, chain, extras, locs, length):
    people = [z] + chain + extras
    movers = chain + extras
    st = {p: "R" for p in people}
    ev, cur = [], rng.choice(locs)
    ev.append(dict(kind="place", actor=z, dest=cur))
    while len(ev) < length:
        r = rng.random()
        if r < 0.30:
            d = rng.choice([l for l in locs if l != cur])
            ev.append(dict(kind="move", actor=z, src=cur, dest=d)); cur = d
        elif r < 0.36:
            ev.append(dict(kind="act", actor=z, tid=rng.choice(NEUTRAL)))
        else:
            p = rng.choice(movers)
            s = st[p]
            if s == "R":
                tid = "leave"
            elif s == "H":
                tid = rng.choice(["enter", "peek", "peek"])
            else:
                tid = rng.choice(["unpeek", "enter"])
            ev.append(dict(kind="act", actor=p, tid=tid)); st[p] = TP[tid]["to"]
    # 收尾：最后一句必须是挪动（故事以物品落定结束）
    if ev[-1]["kind"] != "move":
        d = rng.choice([l for l in locs if l != cur])
        ev.append(dict(kind="move", actor=z, src=cur, dest=d))
    return ev


def swap_points(ev):
    """可交换的相邻对 (i, i+1)：一句开门进出（all），一句他人贴/离玻璃（corridor），两人不同。"""
    pts = []
    for i in range(len(ev) - 1):
        a, b = ev[i], ev[i + 1]
        if a["kind"] != "act" or b["kind"] != "act" or a["actor"] == b["actor"]:
            continue
        ka, kb = TP[a["tid"]]["visible_to"], TP[b["tid"]]["visible_to"]
        if {ka, kb} == {"all", "corridor"}:
            pts.append(i)
    return pts


def fix_srcs(ev):
    cur = None
    for e in ev:
        if e["kind"] == "place":
            cur = e["dest"]
        elif e["kind"] == "move":
            e["src"] = cur; cur = e["dest"]


def render(ev, ctx):
    s = [V["setup"].format(scene=ctx["scene"], locs="、".join(ctx["locs"])), V["cast"].format(cast="、".join(ctx["cast"]))]
    for e in ev:
        if e["kind"] == "place":
            s.append(V["place"].format(X=e["actor"], O=ctx["obj"], L=e["dest"]))
        elif e["kind"] == "move":
            s.append(V["move"].format(X=e["actor"], O=ctx["obj"], S=e["src"], L=e["dest"]))
        else:
            s.append(TP[e["tid"]]["pattern"].replace("{X}", e["actor"]))
    return "".join(s)


def candidate(n, seed):
    """随机出一个候选对（未过判定）。返回 dict 或 None。"""
    rng = random.Random(seed)
    scene, objs, pool = rng.choice(SCENES)
    n_extra = rng.choice([0, 1])
    names = rng.sample(NAMES, n + 1 + n_extra)
    z, chain, extras = names[0], names[1:n + 1], names[n + 1:]
    cast = names[:]
    rng.shuffle(cast)
    ctx = dict(scene=scene, obj=rng.choice(objs), locs=rng.sample(pool, 4), cast=cast, z=z, chain=chain, extras=extras)
    length = rng.randint(4 * n + 4, 6 * n + 6)
    ev = random_events(rng, n, z, chain, extras, ctx["locs"], length)
    pts = swap_points(ev)
    if not pts:
        return None
    i = rng.choice(pts)
    ev2 = [dict(e) for e in ev]
    ev2[i], ev2[i + 1] = ev2[i + 1], ev2[i]
    fix_srcs(ev2)
    pair = {"x": ev, "y": ev2} if rng.random() < 0.5 else {"x": ev2, "y": ev}
    res = dict(n=n, seed=seed, ctx=ctx, swap_at=i)
    for v, e in pair.items():
        L = ledger(e, names, chain)
        res[v] = dict(events=e, story=render(e, ctx), golds=L["golds"], supports=L["supports"],
                      question="以为".join(chain) + f"以为{ctx['obj']}现在在哪里？")
    return res
