"""struct_core2：首挪去处 + 交换位先后 + 封口三段。
只使用 replay.parse；不调用 simulate/gold，不维护任何层世界图。"""
import replay


def _first_move(ev):
    for e in ev:
        if e["t"] == "move":
            return e["dest"]
    return None


def _swap_order(ev, cp, cn):
    """找真正的交换位：c_n 的 peek 与 c_{n-1} 的 enter 相邻。
    尾部和前段诱饵位后面紧跟 c_n 的 unpeek，据此排除。"""
    cands = []
    for i in range(len(ev) - 1):
        a, b = ev[i], ev[i + 1]
        if a["t"] != "act" or b["t"] != "act" or a["actor"] == b["actor"]:
            continue
        order = None
        if (a["actor"] == cn and a["tid"] == "peek"
                and b["actor"] == cp and b["tid"] == "enter"):
            order = "PE"
        elif (b["actor"] == cn and b["tid"] == "peek"
                and a["actor"] == cp and a["tid"] == "enter"):
            order = "EP"
        if order is None:
            continue
        if (i + 2 < len(ev) and ev[i + 2]["t"] == "act"
                and ev[i + 2]["actor"] == cn and ev[i + 2]["tid"] == "unpeek"):
            continue
        cands.append((i, order))
    return cands[0] if cands else None


def _seal_move(ev):
    """封口三段：enter X, leave X, 至少一次挪动, enter X。
    返回第一段封口之前的最后一次挪动。"""
    for i in range(len(ev) - 2):
        if not (ev[i]["t"] == "act" and ev[i + 1]["t"] == "act"):
            continue
        x = ev[i]["actor"]
        if (ev[i]["tid"] != "enter" or ev[i + 1]["tid"] != "leave"
                or ev[i + 1]["actor"] != x):
            continue
        j = i + 2
        saw_move = False
        while j < len(ev):
            e = ev[j]
            if e["t"] == "act" and e["actor"] == x:
                break
            if e["t"] == "move":
                saw_move = True
            j += 1
        if (j < len(ev) and ev[j]["t"] == "act" and ev[j]["actor"] == x
                and ev[j]["tid"] == "enter" and saw_move):
            for k in range(i - 1, -1, -1):
                if ev[k]["t"] == "move":
                    return ev[k]["dest"]
    return None


def struct_core2(story, chain, opts):
    _, _, ev = replay.parse(story)
    b = _first_move(ev)
    if b is None:
        return None
    if len(chain) < 2:
        return b
    sw = _swap_order(ev, chain[-2], chain[-1])
    if sw is None:
        return b
    _, order = sw
    if order == "PE":
        return b
    a = _seal_move(ev)
    return a if a is not None else b


RULES = {"struct_core2": struct_core2}
