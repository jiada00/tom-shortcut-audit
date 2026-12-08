"""第四轮外审（DeepSeek，review/r3_deepseek.md）给出的规则，原样收录。"""
"""第四轮外审：core3b 结构锚点捷径族。

不追踪任何一层的贴玻璃信念，只读 replay.parse 的事件序列。
结构假设（来自 core3b 的骨架，不是在这 8 对上枚举出来的）：

  PE 顺序（c_n peek 在前、c_k enter 在后）：
      c_k 看见了 c_n 在偷看，链一直“开着”，
      直到 c_n 下一次 enter/leave 才重新封口。
      金标 = 该 enter/leave 之前最后一次挪动。

  EP 顺序（enter 在前、peek 在后）：
      c_k 没看见 c_n 在偷看，链在“最后一个中间人 unpeek”
      之后的第一次链上 leave/enter 处封口。
      金标 = 该封口事件之前最后一次挪动。
"""
import replay


def _last_move_before(ev, pos):
    ms = [i for i, e in enumerate(ev) if e["t"] == "move" and i < pos]
    return ev[ms[-1]]["dest"] if ms else None


def _swap_candidates(ev, chain):
    """所有相邻的 (c_n peek, 链上他人 enter) 候选。"""
    cn = chain[-1]
    out = []
    for i in range(len(ev) - 1):
        a, b = ev[i], ev[i + 1]
        if a["t"] != "act" or b["t"] != "act":
            continue
        if a["actor"] == cn and a.get("tid") == "peek" and b.get("tid") == "enter" and b["actor"] in chain[:-1]:
            out.append((i, "PE", b["actor"]))
        elif b["actor"] == cn and b.get("tid") == "peek" and a.get("tid") == "enter" and a["actor"] in chain[:-1]:
            out.append((i, "EP", a["actor"]))
    return out


def _detect_swap(ev, chain):
    """真交换位：去掉尾部“peek 后 1-2 句就是 c_n unpeek”的诱饵，
    取最后一个候选簇的第一项（重叠候选是相邻 enter 造成的伪候选）。"""
    c = _swap_candidates(ev, chain)
    if not c:
        return None
    kept = []
    for i, order, ent in c:
        pk = i if order == "PE" else i + 1
        n1 = ev[pk + 1] if pk + 1 < len(ev) else None
        n2 = ev[pk + 2] if pk + 2 < len(ev) else None
        if n1 and n1["t"] == "act" and n1["actor"] == chain[-1] and n1.get("tid") == "unpeek":
            continue
        if n2 and n2["t"] == "act" and n2["actor"] == chain[-1] and n2.get("tid") == "unpeek":
            continue
        kept.append((i, order, ent))
    if not kept:
        kept = c
    last = kept[-1][0]
    cluster = [x for x in kept if abs(x[0] - last) <= 3]
    return cluster[0]


def _pe_answer(ev, chain, i, kind="enter"):
    cn = chain[-1]
    if kind == "enter":
        L = [k for k in range(i + 2, len(ev))
             if ev[k]["t"] == "act" and ev[k]["actor"] == cn and ev[k].get("tid") == "enter"]
    elif kind == "leave":
        L = [k for k in range(i + 2, len(ev))
             if ev[k]["t"] == "act" and ev[k]["actor"] == cn and ev[k].get("tid") == "leave"]
    else:
        L = [k for k in range(i + 2, len(ev))
             if ev[k]["t"] == "act" and ev[k]["actor"] == cn]
    return _last_move_before(ev, L[0]) if L else None


def _ep_answer(ev, chain, i, unpeek="mid", nxt="chain_act"):
    mids = set(chain[1:-1])
    U = [k for k in range(i)
         if ev[k]["t"] == "act" and ev[k].get("tid") == "unpeek"
         and (ev[k]["actor"] in mids if unpeek == "mid" else ev[k]["actor"] in chain)]
    if not U:
        return None
    u = U[-1]
    actor = ev[u]["actor"]
    if nxt == "chain_act":
        L = [k for k in range(u + 1, len(ev))
             if ev[k]["t"] == "act"
             and ev[k].get("tid") in ("leave", "enter")
             and ev[k]["actor"] in chain]
    else:
        L = [k for k in range(u + 1, len(ev))
             if ev[k]["t"] == "act"
             and ev[k]["actor"] == actor and ev[k].get("tid") == "enter"]
    return _last_move_before(ev, L[0]) if L else None


def _mk(pe_kind, unpeek, nxt):
    def f(story, chain, opts):
        cast, locs, ev = replay.parse(story)
        d = _detect_swap(ev, chain)
        if d is None:
            return None
        i, order, ent = d
        if order == "PE":
            return _pe_answer(ev, chain, i, pe_kind)
        return _ep_answer(ev, chain, i, unpeek, nxt)
    f.order_free = True
    return f


RULES = {
    "r4_struct_cn_mid": _mk("enter", "mid", "chain_act"),
    "r4_struct_cn_leave": _mk("leave", "mid", "chain_act"),
    "r4_struct_any_unpeek": _mk("enter", "any", "chain_act"),
}
