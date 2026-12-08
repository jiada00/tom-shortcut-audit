"""锚点类结构规则族（第三轮外审后新增，推广 GPT header/anchor 与 DeepSeek struct_core2）：
「两个结构锚点 + 一位版本信息」——不追踪任何一层信念，只在题面里按句型位置找两个候选去处，再用交换两句的先后（或一个见证标志）在两者间选。
锚点 A_i(story, chain)：一个存放处或 None；位 B(story, chain)：True / False / None。
规则：单锚点 A_i；双锚点 B ? A_i : A_j（i ≠ j，B 为 None 时退回 A_j）。全部与选项顺序无关（order_free）。
锚点与位按题面缓存，规则只做查表，所以族大（约 13×12×6 条）也便宜。"""
import functools
import replay

_parse = functools.lru_cache(maxsize=4096)(replay.parse)


def _zones(ev, cast):
    """逐事件前的公开区位（只按进出门）与真实贴玻璃状态。"""
    z = {p: "R" for p in cast}
    out = []
    for e in ev:
        out.append(dict(z))
        if e["t"] == "act":
            t = e["tid"]
            z[e["actor"]] = {"leave": "H", "enter": "R", "peek": "HP", "unpeek": "H"}.get(t, z[e["actor"]])
    return out


def _swap_cands(ev, chain):
    """c_n 贴玻璃 与 链上另一人进屋 相邻的位置：[(i, 'PE'|'EP', 后面紧跟 c_n 离开玻璃?)]"""
    cn, out = chain[-1], []
    for i in range(len(ev) - 1):
        a, b = ev[i], ev[i + 1]
        if a["t"] != "act" or b["t"] != "act":
            continue
        if a["actor"] == cn and a["tid"] == "peek" and b["tid"] == "enter" and b["actor"] in chain[:-1]:
            o = "PE"
        elif b["actor"] == cn and b["tid"] == "peek" and a["tid"] == "enter" and a["actor"] in chain[:-1]:
            o = "EP"
        else:
            continue
        nxt = ev[i + 2] if i + 2 < len(ev) else None
        out.append((i, o, bool(nxt and nxt["t"] == "act" and nxt["actor"] == cn and nxt["tid"] == "unpeek")))
    return out


def _seal_prev(ev):
    """DeepSeek：第一个「X 进屋、X 出屋、（至少一次挪动）、X 进屋」段之前的最后一次挪动。"""
    for i in range(len(ev) - 2):
        a, b = ev[i], ev[i + 1]
        if a["t"] != "act" or b["t"] != "act" or a["tid"] != "enter" or b["tid"] != "leave" or a["actor"] != b["actor"]:
            continue
        x, j, mv = a["actor"], i + 2, False
        while j < len(ev) and not (ev[j]["t"] == "act" and ev[j]["actor"] == x):
            mv |= ev[j]["t"] == "move"; j += 1
        if j < len(ev) and ev[j]["tid"] == "enter" and mv:
            for k in range(i - 1, -1, -1):
                if ev[k]["t"] == "move":
                    return ev[k]["dest"]
    return None


@functools.lru_cache(maxsize=8192)
def features(story, chain):
    chain = list(chain)
    cast, locs, ev = _parse(story)
    Z = _zones(ev, cast)
    mv = [i for i, e in enumerate(ev) if e["t"] == "move"]
    dest = lambda i: ev[i]["dest"] if i is not None else None
    c1, cn, mids = chain[0], chain[-1], chain[1:-1]
    A = {"first_move": dest(mv[0]) if mv else None, "last_move": dest(mv[-1]) if mv else None,
         "second_move": dest(mv[1]) if len(mv) > 1 else None}
    for i in range(4):
        A[f"loc{i}"] = locs[i]
    import collections
    cnt = collections.Counter(ev[i]["dest"] for i in mv)
    A["most_moved"] = max(locs, key=lambda l: (cnt[l], -locs.index(l)))
    A["least_moved"] = min(locs, key=lambda l: (cnt[l], locs.index(l)))
    # GPT anchor：首人和末人都在屋里时，某个中间人离开玻璃之后的首次挪动
    fa = None
    for i, e in enumerate(ev):
        if e["t"] == "act" and e["tid"] == "unpeek" and e["actor"] in mids and Z[i][c1] == "R" and Z[i][cn] == "R":
            fa = next((dest(j) for j in mv if j > i), None); break
    A["after_mid_unpeek"] = fa
    A["seal_prev"] = _seal_prev(ev)
    # GPT header：只有 c_n 在走廊且贴着玻璃时的最后一次挪动
    A["cn_solo_peek_move"] = next((dest(i) for i in reversed(mv) if Z[i][cn] == "HP" and all(Z[i][p] == "R" for p in chain[:-1])), None)
    sw = _swap_cands(ev, chain)
    swf = [s for s in sw if not s[2]]
    for tag, L in (("all", sw), ("nounpeek", swf)):
        for sel, s in (("first", L[0] if L else None), ("last", L[-1] if L else None)):
            A[f"after_swap_{tag}_{sel}"] = next((dest(j) for j in mv if s and j > s[0] + 1), None)
            A[f"before_swap_{tag}_{sel}"] = next((dest(j) for j in reversed(mv) if s and j < s[0]), None)
    B = {}
    for tag, L in (("all", sw), ("nounpeek", swf)):
        B[f"PE_{tag}_first"] = (L[0][1] == "PE") if L else None
        B[f"PE_{tag}_last"] = (L[-1][1] == "PE") if L else None
    # GPT header 的见证标志：c_n 最后一次贴玻璃时前缀是否全在走廊
    wit = None
    for i, e in enumerate(ev):
        if e["t"] == "act" and e["actor"] == cn and e["tid"] == "peek":
            wit = all(Z[i][p] != "R" for p in chain[:-1])
    B["cn_peek_witnessed"] = wit
    return A, B


def _single(a):
    def f(story, chain, opts):
        return features(story, tuple(chain))[0].get(a)
    f.order_free = True
    return f


def _pair(b, ai, aj):
    def f(story, chain, opts):
        A, B = features(story, tuple(chain))
        return A.get(ai) if B.get(b) else A.get(aj)
    f.order_free = True
    return f


@functools.lru_cache(maxsize=None)
def family():
    A, B = features(*_probe())
    out = {f"anc_{a}": _single(a) for a in A}
    for b in B:
        for ai in A:
            for aj in A:
                if ai != aj:
                    out[f"anc_{b}?{ai}:{aj}"] = _pair(b, ai, aj)
    return out


def _probe():
    import gen
    for s in range(100):
        c = gen.candidate(3, 1 + s)
        if c:
            return c["x"]["story"], tuple(c["ctx"]["chain"])
