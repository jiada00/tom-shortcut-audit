# exp011 评审 ① 第二轮 DeepSeek 规则，原样收录（review/r1b_deepseek.md）
"""对抗性评审用规则集。

R1_flat_swaporder：纯扁平结构规则。只读 replay.parse、真实状态、句子顺序和 opts，
    不做任何信念模拟；定位「enter/peek 相邻交换位」，按先后取交换位前后的两次落定。
Kn1_cnstate：k=n-1 短链回放 + 末位人物 cn 在 (n-1) 层世界图中的状态投影，
    再补一次扁平感知判定。名字里的 Kn1 即 k=n-1。
"""
import replay

T = replay.T


# ---------- R1：纯扁平结构规则 ----------
def _real_states(ev, cast):
    st = {p: "R" for p in cast}
    out = []
    for e in ev:
        out.append(dict(st))
        if e["t"] == "act":
            to = T[e["tid"]]["to"]
            if to is not None:
                st[e["actor"]] = to
    return out


def _swap_candidates(ev, chain, states):
    """相邻 enter/peek（不同人），peek 由 cn 做，除进/出屋者外链上其余人都在走廊。"""
    cn = chain[-1]
    out = []
    for i in range(len(ev) - 1):
        a, b = ev[i], ev[i + 1]
        if a["t"] != "act" or b["t"] != "act":
            continue
        if {a["tid"], b["tid"]} != {"enter", "peek"}:
            continue
        pk = a if a["tid"] == "peek" else b
        en = a if a["tid"] == "enter" else b
        if pk["actor"] != cn or en["actor"] == cn or en["actor"] not in chain:
            continue
        if all(states[i][c] in ("H", "HP") for c in chain if c != en["actor"]):
            out.append((i, "EP" if a["tid"] == "enter" else "PE"))
    return out


def _last_opt_before(ev, i, opts):
    for j in range(i - 1, -1, -1):
        if ev[j]["t"] == "move" and ev[j]["dest"] in opts:
            return ev[j]["dest"]
    return None


def _first_opt_after(ev, i, opts):
    for j in range(i + 2, len(ev)):
        if ev[j]["t"] == "move" and ev[j]["dest"] in opts:
            return ev[j]["dest"]
    return None


def R1_flat_swaporder(story, chain, opts):
    """找交换位；EP（先 enter 后 peek）取交换位前的落定，PE 取交换位后的落定。"""
    cast, _, ev = replay.parse(story)
    states = _real_states(ev, cast)
    for i, order in _swap_candidates(ev, chain, states):
        a = _last_opt_before(ev, i, opts)
        b = _first_opt_after(ev, i, opts)
        if a is not None and b is not None:
            return a if order == "EP" else b
    # 退化：题面最后落在选项里的那次挪动
    for e in reversed(ev):
        if e["t"] == "move" and e["dest"] in opts:
            return e["dest"]
    return None


# ---------- Kn1：k=n-1 短链 + 末位人物状态投影 ----------
def _perceives(who, state, e, actor):
    if who == actor:
        return True
    if e["t"] == "move":
        return state in ("R", "HP")
    vt = T[e["tid"]]["visible_to"]
    if vt == "all":
        return True
    if vt == "room":
        return state in ("R", "HP")
    if vt == "corridor":
        return state in ("H", "HP")
    raise replay.ReplayError(vt)


def Kn1_cnstate(story, chain, opts):
    n = len(chain)
    if n < 2:
        return replay.gold(story, chain)
    K = n - 1
    cn = chain[-1]
    r = replay.simulate(story, chain[:K])      # k = n-1 < n
    ev = r["ev"]
    wc = ["R"] * (K + 1)                       # wc[k] = 第 k 层图里 cn 的状态
    last = None
    for i, e in enumerate(ev):
        A = set(r["aware"][i])
        old = wc[:]
        # 第 n 层 = 第 n-1 层 + 对 cn 的一次扁平感知判定
        if K in A and _perceives(cn, wc[K], e, e["actor"]):
            if e["t"] == "move":
                last = e["dest"]
        if e["t"] != "act":
            continue
        t = T[e["tid"]]
        if t["to"] is None:
            continue
        if e["actor"] == cn:
            for k in A:
                wc[k] = t["to"]
        if t["arrive_H"] and e["actor"] != cn:
            for k in range(1, K + 1):
                if k in A and e["actor"] == chain[k - 1] and old[k - 1] in ("H", "HP"):
                    wc[k] = old[k - 1]
    return last


RULES = {
    "R1_flat_swaporder": R1_flat_swaporder,
    "Kn1_cnstate": Kn1_cnstate,
}


# ---- 门方补：反向版（成对二选一下，得 0 的规则取反即得 1；评审 ① 第二轮 DeepSeek P0-2）----
def R1_flat_swaporder_inv(story, chain, opts):
    a = R1_flat_swaporder(story, chain, opts)
    o = [x for x in opts if x != a]
    return o[0] if a in opts and len(o) == 1 else a


RULES["R1_flat_swaporder_inv"] = R1_flat_swaporder_inv


def swap_last(story, chain, opts):
    """门方补（DeepSeek R1 的变体）：取最后一个候选交换位；PE → 交换位后第一个落在选项里的去处，EP → 另一个选项。"""
    cast, _, ev = replay.parse(story)
    c = _swap_candidates(ev, chain, _real_states(ev, cast))
    if not c:
        return None
    i, order = c[-1]
    b = _first_opt_after(ev, i, opts)
    if order == "PE" or b is None:
        return b
    o = [x for x in opts if x != b]
    return o[0] if len(o) == 1 else None


def swap_last_inv(story, chain, opts):
    a = swap_last(story, chain, opts)
    o = [x for x in opts if x != a]
    return o[0] if a in opts and len(o) == 1 else a


RULES.update(swap_last=swap_last, swap_last_inv=swap_last_inv)
