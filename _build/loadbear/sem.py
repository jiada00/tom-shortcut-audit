"""exp019 · 信念承重（loadbear）生成器语义：前向模拟。

世界：碰头处 meet（多值）+ 内鬼 M（单个人名）。只追踪两类看法：
  B[path]  路径信念（path = (a1, …, am)：a1 以为 a2 以为 … am 会去的地方；am 的打算是「去碰头」时 = am 以为的碰头处）
  Mb[a]    a 认定的内鬼（一阶；初值 NONE）
打算（policy）：tgt[p] = 他要堵 / 找的人，None = 去碰头。打算路径 P(p) = (p,) + P(tgt[p])。人人都知道（问到的人除外）。

事件（按时间先后，一日一件）：
  tell(s, h, v)    s 私下告诉 h 碰头在 v：门 Mb[h] ≠ s 时 B[(h,)] := v
  see(o, a)        o 暗中看见 a 动身：a 的去处 = B[P(a)]（此刻）；门 Mb[o] ≠ a 时 B[(o,)+P(a)] := 该值
  accuse(s, h, z)  s 私下对 h 说 z 是内鬼：门 Mb[h] ≠ s 时 Mb[h] := z
所有门都用事件之前的状态判。see 的被看者此刻若毫无打算（B[P(a)] = INIT），故事不合法。

问句：next = (X,) + P(c2) 在最后的值；why = 给定 X 的去处 P，哪个选项链的值 = P。
"""
from __future__ import annotations

INIT = "（无）"
NONE = "（无人）"


def ppath(tgt, p):
    out = [p]
    seen = {p}
    while tgt.get(out[-1]) is not None:
        q = tgt[out[-1]]
        if q in seen:
            raise ValueError("policy cycle")
        out.append(q)
        seen.add(q)
    return tuple(out)


def simulate(events, tgt, skip=frozenset()):
    """events: list of dict(kind, s/h/v | o/a | s/h/z, id)；按列表顺序 = 时间顺序。
    返回 (B, Mb, log)。log[path] = [(事件序号, 值)]（只记生效的写入）；
    eff[i] = 该事件是否生效；val[i] = see 事件读到的值；bad = 不合法的 see 序号列表。"""
    B, Mb = {}, {}
    log, eff, val, bad = {}, {}, {}, []
    for i, e in enumerate(events):
        if i in skip:
            continue
        k = e["kind"]
        if k == "tell":
            ok = Mb.get(e["h"], NONE) != e["s"]
            eff[i] = ok
            if ok:
                B[(e["h"],)] = e["v"]
                log.setdefault((e["h"],), []).append((i, e["v"]))
        elif k == "see":
            pa = ppath(tgt, e["a"])
            v = B.get(pa, INIT)
            val[i] = v
            if v == INIT:
                bad.append(i)
            ok = Mb.get(e["o"], NONE) != e["a"]
            eff[i] = ok
            if ok and v != INIT:
                path = (e["o"],) + pa
                B[path] = v
                log.setdefault(path, []).append((i, v))
        elif k == "accuse":
            ok = Mb.get(e["h"], NONE) != e["s"]
            eff[i] = ok
            if ok:
                Mb[e["h"]] = e["z"]
        else:
            raise ValueError(k)
    return dict(B=B, Mb=Mb, log=log, eff=eff, val=val, bad=bad)


def value(events, tgt, path, skip=frozenset()):
    return simulate(events, tgt, skip)["B"].get(tuple(path), INIT)


def trace(events, tgt, path):
    """从问句路径往回追：最后一次生效写入 → 若是 see 则追被看者打算路径在该时刻的最后生效写入 → … 直到 tell。
    返回事件序号列表（顶层在前）。"""
    st = simulate(events, tgt)
    out = []
    path, upto = tuple(path), len(events)
    while True:
        ws = [i for i, _ in st["log"].get(path, []) if i < upto]
        if not ws:
            out.append(None)
            return out
        i = ws[-1]
        out.append(i)
        e = events[i]
        if e["kind"] == "tell":
            return out
        path, upto = ppath(tgt, e["a"]), i


def layer_necessary(events, tgt, path, tr):
    """每层必要：删去追溯链上任一事件，问句路径的值改变。返回逐层布尔（顶层在前）。"""
    g = value(events, tgt, path)
    return [value(events, tgt, path, skip=frozenset([i])) != g for i in tr]


def chain_paths(tgt, X, k):
    """为 why 题：X 的候选目标 T（及「自己去碰头」）→ 链 (X,)+P(T)。"""
    out = {"(self)": (X,)}
    for p in tgt:
        if p == X:
            continue
        out[p] = (X,) + ppath(tgt, p)
    return out
