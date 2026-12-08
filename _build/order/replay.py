"""exp010 回放器：只读题面文本 + vocab.json，从文本事件重算金标。与 gen.py 不共享代码。
做法：前向模拟「信念树」——对问句里的链 x1..xK，逐事件维护各层视角（x_k 眼中谁在看）与各层视角下的物品位置。
只认词表模板与固定的放物/挪动句式；遇到不认识的句子直接抛错（不做自由推断）。"""
import json, re
from pathlib import Path

_V = {t["id"]: t for t in json.load(open(Path(__file__).parent / "vocab.json"))["templates"]}


class ReplayError(Exception):
    pass


def parse(story):
    sents = [s for s in story.split("。") if s]
    m = re.fullmatch(r"(.+?)里有(.+?)三个存放处", sents[0])
    if not m:
        raise ReplayError("首句")
    locs = m.group(2).split("、")
    m = re.fullmatch(r"(.+?)都在屋里", sents[1])
    if not m:
        raise ReplayError("次句")
    cast = m.group(1).split("、")
    alt = "|".join(re.escape(c) for c in cast)
    tmpl = []
    for tid, t in _V.items():
        pat = re.escape(t["pattern"].rstrip("。")).replace(re.escape("{X}"), "{X}").replace("\\{X\\}", "{X}")
        tmpl.append((tid, re.compile("^" + pat.replace("{X}", f"({alt})") + "$")))
    place = re.compile(rf"^({alt})把(.+?)放进了(.+?)里$")
    move = re.compile(rf"^({alt})把(.+?)从(.+?)里拿出来，放进了(.+?)里$")
    ev = []
    for s in sents[2:]:
        mm = place.match(s)
        if mm:
            ev.append(dict(t="place", actor=mm.group(1), dest=mm.group(3), text=s)); continue
        mm = move.match(s)
        if mm:
            ev.append(dict(t="move", actor=mm.group(1), dest=mm.group(4), text=s)); continue
        for tid, rx in tmpl:
            mm = rx.match(s)
            if mm:
                ev.append(dict(t="act", tid=tid, actor=mm.group(1), text=s)); break
        else:
            raise ReplayError("不认识的句子: " + s)
    return cast, ev


def _run(cast, ev, chain):
    """返回 (各层末位置 loc[1..K], 每个事件的真实目击集合)。"""
    K = len(chain)
    actual = {p: True for p in cast}
    believed = [None] + [{p: True for p in cast} for _ in range(K)]  # believed[k][p]：x_k 眼中 p 是否在看
    loc = [None] * (K + 1)
    obs_all = []
    for e in ev:
        if e["t"] == "act":
            t = _V[e["tid"]]
            obs = {e["actor"]} if not t["visible"] else {p for p in cast if actual[p] and p != e["actor"]} | {e["actor"]}
        else:
            obs = {p for p in cast if actual[p]}
        obs_all.append(obs)
        hidden = e["t"] == "act" and not _V[e["tid"]]["visible"]
        vis = [False] * (K + 1)
        vis[1] = chain[0] in obs
        for k in range(2, K + 1):
            vis[k] = vis[k - 1] and believed[k - 1][chain[k - 1]] and not hidden
        if e["t"] in ("place", "move"):
            for k in range(1, K + 1):
                if vis[k]:
                    loc[k] = e["dest"]
        elif e["t"] == "act" and _V[e["tid"]]["sees"] is not None:
            new = bool(_V[e["tid"]]["sees"])
            for k in range(1, K + 1):
                if vis[k] and _V[e["tid"]]["visible"]:
                    believed[k][e["actor"]] = new
            actual[e["actor"]] = new
    return loc, obs_all


def gold(story, chain):
    cast, ev = parse(story)
    loc, _ = _run(cast, ev, chain)
    return loc[len(chain)]


def reality(story):
    cast, ev = parse(story)
    return [e["dest"] for e in ev if e["t"] in ("place", "move")][-1]


def saw(story, move_text, person):
    """某次挪动（按整句匹配）发生时，person 是否真实看见。"""
    cast, ev = parse(story)
    _, obs = _run(cast, ev, [cast[0]])
    for e, o in zip(ev, obs):
        if e["t"] in ("place", "move") and e["text"] == move_text:
            return person in o
    raise ReplayError("找不到该挪动")
