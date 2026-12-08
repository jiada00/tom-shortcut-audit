"""exp011 回放器：只读题面文本 + vocab.json，单遍前向模拟嵌套信念，出金标。与 gen.py 不共享代码。
做法：对问句链 c1..cK，逐事件同时维护 K+1 层「世界图」W[0..K]（W[0]=真实；W[k]=c1 以为…ck 以为的各人状态与物品位置）。
某事件进入第 k 层，当且仅当进入第 k-1 层、且按 W[k-1] 里 ck 的状态 ck 感知得到该事件（本人动作总感知）。
ck 到走廊的那一刻（W[k] 收到 ck 的 leave），W[k] 里走廊各人的贴玻璃与否 := W[k-1] 的值。
不认识的句子直接抛错（不做自由推断）。variant 只供 rules.py 做语义变体：no_snapshot / peeker_blind / trunc=d。"""
import json, re
from pathlib import Path

VOC = json.load(open(Path(__file__).parent / "vocab.json"))
T = {t["id"]: t for t in VOC["templates"]}


class ReplayError(Exception):
    pass


def _rx(pat, alt):
    s = re.escape(pat.rstrip("。"))
    for k, g in (("X", f"(?P<X>{alt})"), ("O", "(?P<O>.+?)"), ("S", "(?P<S>.+?)"), ("L", "(?P<L>.+?)")):
        s = s.replace(re.escape("{" + k + "}"), g)
    return re.compile("^" + s + "$")


def parse(story):
    sents = [s for s in story.split("。") if s]
    m = re.match(r"^(.+?)里有(.+?)四个存放处$", sents[0])
    if not m:
        raise ReplayError("首句")
    locs = m.group(2).split("、")
    i = 1
    while not sents[i].endswith("都在屋里"):
        i += 1  # 跳过布置说明句（单向玻璃、走廊、隔音）
    cast = sents[i][: -len("都在屋里")].split("、")
    alt = "|".join(re.escape(c) for c in cast)
    rx_place, rx_move = _rx(VOC["place"], alt), _rx(VOC["move"], alt)
    rx_t = [(tid, _rx(t["pattern"], alt)) for tid, t in T.items()]
    ev = []
    for s in sents[i + 1:]:
        mm = rx_move.match(s)
        if mm:
            ev.append(dict(t="move", actor=mm["X"], dest=mm["L"], src=mm["S"], text=s)); continue
        mm = rx_place.match(s)
        if mm:
            ev.append(dict(t="move", actor=mm["X"], dest=mm["L"], src=None, text=s)); continue
        for tid, rx in rx_t:
            mm = rx.match(s)
            if mm:
                ev.append(dict(t="act", tid=tid, actor=mm["X"], text=s)); break
        else:
            raise ReplayError("不认识的句子: " + s)
    for e in ev:
        if e["t"] == "move" and e["dest"] not in locs:
            raise ReplayError("未知存放处: " + e["dest"])
    return cast, locs, ev


def _perceives(who, state, e, actor, variant):
    """who 在 state（该层的世界图里 who 的状态）下是否感知事件 e。"""
    if who == actor:
        return True
    if variant.get("peeker_blind_all") and state == "HP" and e["t"] != "move" and T[e["tid"]]["visible_to"] != "room":
        return False  # 稳健变体（评审 ① 第二轮 DeepSeek P1-1）：贴玻璃的人对走廊与进出门动静一概不留意
    if variant.get("peek_only_HP") and e["t"] == "act" and e["tid"] in ("peek", "unpeek") and state != "HP":
        return False  # 敏感性变体（同上）：走廊里没贴玻璃的人不留意别人贴/离玻璃；只报告，不作门
    if e["t"] == "move":
        return state in ("R", "HP")
    vt = T[e["tid"]]["visible_to"]
    if vt == "all":
        return True
    if vt == "room":
        return state in ("R", "HP")
    if vt == "corridor":
        if variant.get("peeker_blind") and state == "HP":
            return False
        return state in ("H", "HP")
    raise ReplayError(vt)


def simulate(story, chain, variant=None):
    """返回 dict(loc=[各层末位置 0..K], support=[各层最后一次挪动的事件下标 0..K], aware=[[事件 i 进入的层集合]], ev=..., cast=...)。"""
    variant = variant or {}
    cast, locs, ev = parse(story)
    K = len(chain)
    W = [{p: "R" for p in cast} for _ in range(K + 1)]
    loc = [None] * (K + 1)
    sup = [None] * (K + 1)
    aware_all = []
    trunc = variant.get("trunc")  # 第 k>d 层用 W[d] 里 ck 的状态判感知（深处的人共享 c_d 的「谁在看」图）
    for i, e in enumerate(ev):
        aware = [True] + [False] * K
        for k in range(1, K + 1):
            if not aware[k - 1]:
                break
            src = k - 1 if trunc is None or k - 1 <= trunc else trunc
            aware[k] = _perceives(chain[k - 1], W[src][chain[k - 1]], e, e["actor"], variant)
        aware_all.append([k for k in range(K + 1) if aware[k]])
        if e["t"] == "move":
            for k in range(K + 1):
                if aware[k]:
                    loc[k], sup[k] = e["dest"], i
            continue
        t = T[e["tid"]]
        if t["to"] is None:
            continue
        old = [dict(w) for w in W]
        for k in range(K + 1):
            if aware[k]:
                W[k][e["actor"]] = t["to"]
        if t["arrive_H"] and not variant.get("no_snapshot"):
            for k in range(1, K + 1):
                if aware[k] and e["actor"] == chain[k - 1]:
                    for q in cast:
                        if q != e["actor"] and old[k - 1][q] in ("H", "HP"):
                            W[k][q] = old[k - 1][q]
    return dict(loc=loc, support=sup, aware=aware_all, ev=ev, cast=cast, locs=locs)


def gold(story, chain):
    return simulate(story, chain)["loc"][len(chain)]


def reality(story):
    return simulate(story, [])["loc"][0]


def saw(story, move_text, person):
    """某次挪动（按整句匹配）发生时，person 是否真实感知（第 1 层）。"""
    r = simulate(story, [person])
    for e, a in zip(r["ev"], r["aware"]):
        if e["t"] == "move" and e["text"] == move_text:
            return 1 in a
    raise ReplayError("找不到该挪动")
