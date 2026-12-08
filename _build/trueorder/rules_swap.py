"""exp011 门：交换位结构规则族（评审 ① 第二轮 DeepSeek R1_flat_swaporder 的推广）。
不做信念模拟：在题面里找「两名不同链上人物、相邻两句、其中一句是贴玻璃/离开玻璃」的候选位，
按选位法挑一个，再按 (两句类型, 先后) 查方向表：取「候选位之后第一个落在选项里的去处」(new) 或另一个选项 (old)。
族 = 选位法 × 过滤 × 全部方向表；只要任一成员成对分 > 门限即判该对不合格。"""
import functools, itertools
import replay

T = replay.T
CORR = {"peek", "unpeek"}
MOVE = {"enter", "leave"}


def _states(ev, cast):
    st = {p: "R" for p in cast}
    out = []
    for e in ev:
        out.append(dict(st))
        if e["t"] == "act" and T[e["tid"]]["to"] is not None:
            st[e["actor"]] = T[e["tid"]]["to"]
    return out


def candidates(ev, chain, cast, filt):
    sts = _states(ev, cast)
    out = []
    for i in range(len(ev) - 1):
        a, b = ev[i], ev[i + 1]
        if a["t"] != "act" or b["t"] != "act" or a["actor"] == b["actor"]:
            continue
        if a["actor"] not in chain or b["actor"] not in chain:
            continue
        ts = {a["tid"], b["tid"]}
        if not (ts & CORR) or not (ts <= CORR | MOVE):
            continue
        if filt == "cn" and chain[-1] not in (a["actor"], b["actor"]):
            continue
        if filt == "allH":
            others = [c for c in chain if c not in (a["actor"], b["actor"])]
            if not all(sts[i][c] in ("H", "HP") for c in others):
                continue
        out.append((i, (a["tid"], b["tid"])))
    return out


@functools.lru_cache(maxsize=8192)
def _cands(story, chain, filt):
    cast, _, ev = replay.parse(story)
    return tuple(candidates(ev, list(chain), cast, filt))


def _after(ev, i, opts):
    for j in range(i + 2, len(ev)):
        if ev[j]["t"] == "move" and ev[j]["dest"] in opts:
            return ev[j]["dest"]
    return None


def _before(ev, i, k):
    """候选位之前，往回数第 k 个不同的去处（4 选项口径下「旧」答案的三种取法）。"""
    seen = []
    for j in range(i - 1, -1, -1):
        if ev[j]["t"] == "move" and ev[j]["dest"] not in seen:
            seen.append(ev[j]["dest"])
            if len(seen) == k:
                return ev[j]["dest"]
    return None


KEYS = [("peek", "enter"), ("enter", "peek"), ("peek", "leave"), ("leave", "peek"),
        ("unpeek", "enter"), ("enter", "unpeek"), ("unpeek", "leave"), ("leave", "unpeek")]


def make(sel, filt, table, k):
    tab = dict(zip(KEYS, table))

    def f(story, chain, opts):
        cast, _, ev = replay.parse(story)
        cs = [c for c in _cands(story, tuple(chain), filt) if c[1] in tab and _after(ev, c[0], opts) is not None]
        if not cs:
            return None
        i, key = cs[-1] if sel == "last" else cs[0]
        return _after(ev, i, opts) if tab[key] == "new" else _before(ev, i, k)
    return f


@functools.lru_cache(maxsize=None)
def family():
    """方向表只取「成对相反」的那些（同一组两句、先后相反 → 一个取新、一个取旧），否则两版答同一个、成对分必为 0。
    旧 = 候选位前往回第 k 个不同去处，k = 1..3（4 选项口径）。"""
    R = {}
    for bits in itertools.product(["new", "old"], repeat=4):
        table = []
        for b in bits:
            table += [b, "old" if b == "new" else "new"]
        for k in (1, 2, 3):
            for sel in ("first", "last"):
                for filt in ("none", "cn", "allH"):
                    R[f"swap_{sel}_{filt}_k{k}_" + "".join(x[0] for x in bits)] = make(sel, filt, tuple(table), k)
    return R
