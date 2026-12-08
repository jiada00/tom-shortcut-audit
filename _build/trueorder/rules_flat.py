"""「少追踪若干层」捷径族（第三轮外审后重写：GPT P0-3 / DeepSeek P1-1 指出旧版扁平展开的见证口径用真实位置，与金标不等价）。
做法：与回放器同一套嵌套世界图 W[0..n]，但第 k 层判断「c_k 感知不感知某事件」时，用哪张图里 c_k 的状态可以被换掉：
- k ∈ S（追踪层）：用 W[k-1] 里 c_k 的状态——这就是完整算法；
- k ∉ S（未追踪层）按 mode 用更粗的替代量：
  true   = 真实状态 W[0]（「他在哪儿我就当大家都知道」）；
  pub    = 只按公开进出门推断的区位（在走廊就当没贴玻璃）；
  always = 只按公开进出门推断，在走廊就当一直贴着玻璃；
  near   = 最近一个被追踪的下层图 W[j]（j < k 中最大的追踪层，无则 W[0]）。
第 1 层总是用真实状态（与回放器相同）。S = {2..n} 时与回放器逐事件相同（脚本 fuzz 核对：check_flat.py）；
任一真子集 × 任一 mode 都是「至少有一层没被跟踪、用更粗的东西代替」的规则（readme 二·第 3 条）。
自己实现一遍而不调用 replay.simulate，以免和回放器共享出错点；只共享 replay.parse 与 vocab。"""
import itertools, functools
import replay

_parse = functools.lru_cache(maxsize=4096)(replay.parse)  # 只读使用

T = replay.T
MODES = ("true", "pub", "always", "near")


def _sees(state, e, who, actor):
    if who == actor:
        return True
    if e["t"] == "move":
        return state in ("R", "HP")
    vt = T[e["tid"]]["visible_to"]
    if vt == "all":
        return True
    if vt == "room":
        return state in ("R", "HP")
    return state in ("H", "HP")  # corridor


def flat(story, chain, S, mode="true", snapshot=True):
    cast, locs, ev = _parse(story)
    n = len(chain)
    W = [{p: "R" for p in cast} for _ in range(n + 1)]
    pub = {p: "R" for p in cast}
    ans = None
    for e in ev:
        aware = [True] + [False] * n
        for k in range(1, n + 1):
            if not aware[k - 1]:
                break
            c = chain[k - 1]
            if k == 1 or k in S:
                st = W[k - 1][c]
            elif mode == "true":
                st = W[0][c]
            elif mode == "pub":
                st = pub[c]
            elif mode == "always":
                st = "HP" if pub[c] == "H" else pub[c]
            else:  # near
                j = max([i for i in S if i < k] + [1])
                st = W[j - 1][c] if j > 1 else W[0][c]
            aware[k] = _sees(st, e, c, e["actor"])
        if e["t"] == "move":
            if aware[n]:
                ans = e["dest"]
            continue
        to = T[e["tid"]]["to"]
        if e["tid"] in ("leave", "enter"):
            pub[e["actor"]] = to
        if to is None:
            continue
        old = [dict(w) for w in W]
        for k in range(n + 1):
            if aware[k]:
                W[k][e["actor"]] = to
        if snapshot and T[e["tid"]]["arrive_H"]:
            for k in range(1, n + 1):
                if aware[k] and e["actor"] == chain[k - 1]:
                    for q in cast:
                        if q != e["actor"] and old[k - 1][q] in ("H", "HP"):
                            W[k][q] = old[k - 1][q]
    return ans


def _mk(S, mode):
    def f(story, chain, opts):
        return flat(story, chain, S, mode)
    f.order_free = True
    return f


def family(n, proper=True):
    """S ⊆ {2..n}（proper=True 去掉全集）× 4 种未追踪替代量。S 为空时 near = true，只留一份。"""
    out = {}
    layers = list(range(2, n + 1))
    for r in range(len(layers) + 1):
        for S in itertools.combinations(layers, r):
            if proper and len(S) == len(layers):
                continue
            tag = "".join(map(str, S)) or "0"
            for m in MODES:
                if m == "near" and not S:
                    continue
                out[f"flat_S{tag}_{m}"] = _mk(set(S), m)
    return out


def full(story, chain, opts=None):
    return flat(story, chain, set(range(2, len(chain) + 1)))
