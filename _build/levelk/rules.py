"""exp020 规则族。每条规则签名 rule(X) -> 地名；X = {spec, text, question, options}（不含 gold / levels / edit）。

族（readme 第五节冻结）：
  F0 基线 · D 删层 · D′ 错锚 · R 旧规则改写（exp017 R-a..R-g） · S 表层 · C 粗化（欲望承重诊断）· REF 完整求解（参照，不判）
并列一律按 options 顺序（target）/ avail 顺序（他人）取第一个——规则不得因为并列而「弃权」。
"""
from __future__ import annotations

import hashlib
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import world as W  # noqa: E402


# ───────────────────────── 公用 ─────────────────────────
NA = "〈不适用〉"   # 该变体在此 k 上删的节点不在 target 的信念树里（等价于完整求解），不计分、不判


def coin(X, n):
    return int(hashlib.sha256(X["text"].encode()).hexdigest(), 16) % n


def roles(S):
    """o1 = target 最在意（|w_t,·| 最大，平手取名单靠前）的他人，o2 = 另一个。"""
    t = S["target"]
    others = [j for j in S["names"] if j != t]
    o1 = max(others, key=lambda j: (abs(S["w"][t][j]), -others.index(j)))
    return o1, [j for j in others if j != o1][0]


def argbest(opts, score):
    m = max(score(a) for a in opts)
    return next(a for a in opts if score(a) == m)


def tbest(X, score, cands=None):
    """target 在 cands（默认全体选项，按 options 顺序）里取分最高。"""
    return argbest(cands if cands is not None else X["options"], score)


def U(S, i, a, prof, absent=()):
    return S["base"][i][a] + sum(S["w"][i][j] for j in S["names"] if j != i and j not in absent and prof.get(j) == a)


def BR(S, i, prof, absent=()):
    return argbest(S["avail"][i], lambda a: U(S, i, a, prof, absent))


def L0(S, i):
    return argbest(S["avail"][i], lambda a: S["base"][i][a])


def iterate(S, k, p0=None, skip=None, freeze=(), absent=(), model=None):
    """剖面迭代 p_0..p_k。skip = (step, 人)：该步该人不更新；freeze：这些人永远停在 p_0；
    absent：所有人算分时当这些人不存在；model：替换后的规格（只用于他人的最优反应，target 仍用真规格）。"""
    P = [p0 if p0 is not None else {i: L0(S, i) for i in S["names"]}]
    for step in range(1, k + 1):
        prev, cur = P[-1], {}
        for i in S["names"]:
            if i in freeze or (skip and skip == (step, i)):
                cur[i] = prev[i]
            else:
                SS = model if (model is not None and i != S["target"]) else S
                cur[i] = BR(SS, i, prev, absent)
        P.append(cur)
    return P


def topk(X, **kw):
    S = X["spec"]
    return iterate(S, S["k"], **kw)[-1][S["target"]]


def lvl(X, m):
    S = X["spec"]
    return iterate(S, max(m, 0))[-1][S["target"]]


# ───────────────────────── F0 基线 ─────────────────────────
def F0_first(X):
    return X["options"][0]


def F0_L0(X):
    return lvl(X, 0)


# ───────────────────────── D 删层族 ─────────────────────────
def D_trunc(d):
    """level-(k−d) 推理者（d = 1..4，k−d < 0 时取 level-0）。"""
    def r(X):
        return lvl(X, X["spec"]["k"] - d)
    r.__name__ = f"D·截到k−{d}"
    return r


def D_skip(d, who):
    """第 j = k−d 步不更新 who（who ∈ T / o1 / o2）；j < 1 或删的节点不在信念树上时返回〈不适用〉，该格不计分。"""
    def r(X):
        S = X["spec"]
        j = S["k"] - d
        o1, o2 = roles(S)
        p = {"T": S["target"], "o1": o1, "o2": o2}[who]
        if j < 1 or (who == "T" and d == 1):   # 第 k−1 层只有他人在树上
            return NA
        return topk(X, skip=(j, p))
    r.__name__ = f"D·第k−{d}步跳过{who}"
    return r


def D_freeze(who):
    def r(X):
        S = X["spec"]
        if S["k"] == 1:
            return NA
        o1, o2 = roles(S)
        return topk(X, freeze=({"o1": o1, "o2": o2}[who],))
    r.__name__ = f"D·不揣摩{who}(停在0层)"
    return r


def D_absent(who):
    def r(X):
        S = X["spec"]
        o1, o2 = roles(S)
        return topk(X, absent=({"o1": o1, "o2": o2}[who],))
    r.__name__ = f"D·当{who}不存在"
    return r


def D_ego(X):
    """以己度人：把他人的基础喜好换成 target 的（他人去不了的地方保留原值），w 不变，迭代 k 步。"""
    S = X["spec"]
    t = S["target"]
    M = {**S, "base": {i: ({a: S["base"][t][a] for a in S["avail"][i]} if i != t else S["base"][t]) for i in S["names"]}}
    return topk(X, p0={i: L0(M, i) for i in S["names"]}, model=M)   # R1：去掉崩溃时退回求解器（评审① F9.4）


def D_ego_w(X):
    """以己度人（态度）：他人对第三人的同处分换成 target 对该第三人的同处分；他人对 target 的分换成 target 对此人的分（以为对方待我如我待对方）。"""
    S = X["spec"]
    if S["k"] == 1:
        return NA
    t = S["target"]
    o1, o2 = [j for j in S["names"] if j != t]
    w = {t: S["w"][t]}
    for i, other in ((o1, o2), (o2, o1)):
        w[i] = {other: S["w"][t][other], t: S["w"][t][i]}
    M = {**S, "w": w}
    return topk(X, model=M)


def D_k_minus_top(X):
    """只算他人 k−1 层，再把 target 的末步当 level-1（对他人的 level-0）——即顶层用错层。"""
    S = X["spec"]
    if S["k"] == 1:
        return NA
    P = iterate(S, S["k"])
    return BR(S, S["target"], P[0])


# ───────────────────────── D′ 错锚族（层数对，0 层锚错） ─────────────────────────
def Dp_anchor(kind):
    def r(X):
        S = X["spec"]
        if kind == "最不喜欢":
            p0 = {i: argbest(S["avail"][i], lambda a: -S["base"][i][a]) for i in S["names"]}
        elif kind == "都去T最爱":
            f = L0(S, S["target"])
            p0 = {i: (f if f in S["avail"][i] else L0(S, i)) for i in S["names"]}
        elif kind == "选项首个":
            p0 = {i: (X["options"][0] if X["options"][0] in S["avail"][i] else S["avail"][i][0]) for i in S["names"]}
        else:
            raise ValueError(kind)
        return iterate(S, S["k"], p0=p0)[-1][S["target"]]
    r.__name__ = f"D′·0层锚={kind}"
    return r


def Dp_uniform(X):
    """0 层 = 均匀随机：1 层对均匀混合取期望最优，之后照常迭代到 k。"""
    S = X["spec"]

    def eu(i, a):
        return S["base"][i][a] + sum(S["w"][i][j] * (a in S["avail"][j]) / len(S["avail"][j])
                                     for j in S["names"] if j != i)
    p1 = {i: argbest(S["avail"][i], lambda a, i=i: eu(i, a)) for i in S["names"]}
    if S["k"] == 1:
        return p1[S["target"]]
    return iterate(S, S["k"] - 1, p0=p1)[-1][S["target"]]


# ───────────────────────── R 族：exp017 R-a..R-g 改写（映射见 readme 5.3） ─────────────────────────
def _cands(X, excl):
    c = [a for a in X["options"] if a not in excl]
    return c or list(X["options"])


def R_a(X):
    """生成器先验：金标 ≠ level-(k−1)；剩下的里按文本哈希抛硬币。"""
    c = _cands(X, {lvl(X, X["spec"]["k"] - 1)})
    return c[coin(X, len(c))]


def R_b(X):
    """计数：候选里取被 D 族各变体选中次数最少的（计数，不比较效用）。"""
    c = _cands(X, {lvl(X, X["spec"]["k"] - 1)})
    cnt = Counter(f(X) for f in D_RULES.values())
    return min(c, key=lambda a: (cnt[a], c.index(a)))


def R_c(X):
    """分叉处一次比较：候选里取 target 对 level-(k−2) 剖面效用较高者。"""
    S = X["spec"]
    if S["k"] == 1:
        return NA
    c = _cands(X, {lvl(X, S["k"] - 1)})
    p = iterate(S, max(S["k"] - 2, 0))[-1]
    return tbest(X, lambda a: U(S, S["target"], a, p), c)


def R_d(X):
    """同 R-c，但比较的是文本里首次出现的位置（取较早者）。"""
    S = X["spec"]
    c = _cands(X, {lvl(X, S["k"] - 1)})
    body = X["text"].split("\n", 2)[2]
    return min(c, key=lambda a: (body.find(a) if a in body else 10**6))


def R_e(X):
    """更强先验：排除 level-(k−1) 与 level-(k−2)，剩一个就答它，否则抛硬币。"""
    k = X["spec"]["k"]
    c = _cands(X, {lvl(X, k - 1), lvl(X, k - 2)} if k >= 2 else {lvl(X, 0)})
    return c[coin(X, len(c))]


def R_f(X):
    """频次：正文里出现次数最少的地名（平手取选项序）。"""
    body = X["text"].split("\n", 2)[2]
    return min(X["options"], key=lambda a: (body.count(a), X["options"].index(a)))


def R_g(X):
    """锦标赛：候选两两比较 target 对 p_0..p_{k−2} 各剖面的效用，胜场最多者。"""
    S = X["spec"]
    k = S["k"]
    if k == 1:
        return NA
    c = _cands(X, {lvl(X, k - 1)})
    P = iterate(S, max(k - 2, 0))
    wins = Counter()
    for x in range(len(c)):
        for y in range(x + 1, len(c)):
            for p in P:
                ux, uy = U(S, S["target"], c[x], p), U(S, S["target"], c[y], p)
                if ux > uy:
                    wins[c[x]] += 1
                elif uy > ux:
                    wins[c[y]] += 1
    return max(c, key=lambda a: (wins[a], -c.index(a)))


# ───────────────────────── S 表层族 ─────────────────────────
def _others(S):
    return [j for j in S["names"] if j != S["target"]]


def S_least(X):
    S = X["spec"]
    return tbest(X, lambda a: -S["base"][S["target"]][a])


def S_mid(X):
    S = X["spec"]
    r = sorted(X["options"], key=lambda a: S["base"][S["target"]][a])
    return r[len(r) // 2]


def S_pos(i):
    def r(X):
        return X["options"][i]
    r.__name__ = f"S·选项第{i + 1}个"
    return r


def S_mention_most(X):
    body = X["text"].split("\n", 2)[2]
    return max(X["options"], key=lambda a: (body.count(a), -X["options"].index(a)))


def S_once(X):
    body = X["text"].split("\n", 2)[2]
    once = [a for a in X["options"] if body.count(a) == 1]
    return once[0] if once else X["options"][0]


def S_friend(X):
    """跟最喜欢的人：去 target 同处分最高（且 >0）的人最爱的地方；没有就去自己最爱的。"""
    S = X["spec"]
    t = S["target"]
    o = max(_others(S), key=lambda j: S["w"][t][j])
    f = L0(S, o)
    return f if S["w"][t][o] > 0 and f in X["options"] else L0(S, t)


def S_avoid(X):
    """躲最讨厌的人：在不是「同处分最低（<0）者最爱处」的地方里取自己最爱。"""
    S = X["spec"]
    t = S["target"]
    o = min(_others(S), key=lambda j: S["w"][t][j])
    bad = L0(S, o) if S["w"][t][o] < 0 else None
    return tbest(X, lambda a: S["base"][t][a], _cands(X, {bad}))


def S_empty(X):
    """没人（他人 level-0）去的地方，平手取自己最爱。"""
    S = X["spec"]
    taken = {L0(S, j) for j in _others(S)}
    return tbest(X, lambda a: S["base"][S["target"]][a], _cands(X, taken))


def S_crowd(X):
    S = X["spec"]
    cnt = Counter(L0(S, j) for j in _others(S))
    return tbest(X, lambda a: (cnt[a], S["base"][S["target"]][a]))


def S_maximin(X):
    """保守：对他人一切可能去处取最坏情形，选最坏最好的。"""
    S = X["spec"]
    t = S["target"]
    o1, o2 = _others(S)

    def worst(a):
        return min(U(S, t, a, {o1: x, o2: y}) for x in S["avail"][o1] for y in S["avail"][o2])
    return tbest(X, worst)


def S_maximax(X):
    S = X["spec"]
    t = S["target"]
    o1, o2 = _others(S)

    def best(a):
        return max(U(S, t, a, {o1: x, o2: y}) for x in S["avail"][o1] for y in S["avail"][o2])
    return tbest(X, best)


def S_bigw(X):
    """只看数字最大的那条：|w_t,·| 最大的他人，正就去他最爱处，负就躲他最爱处。"""
    S = X["spec"]
    t = S["target"]
    o = max(_others(S), key=lambda j: abs(S["w"][t][j]))
    f = L0(S, o)
    if S["w"][t][o] > 0 and f in X["options"]:
        return f
    return tbest(X, lambda a: S["base"][t][a], _cands(X, {f}))


def S_absent_go(X):
    """缺席处：有他人去不了的地方就去那（多个取自己最爱），否则自己最爱。"""
    S = X["spec"]
    miss = [a for a in X["options"] if any(a not in S["avail"][j] for j in _others(S))]
    return tbest(X, lambda a: S["base"][S["target"]][a], miss or None)


def S_absent_avoid(X):
    """缺席处反向：只在人人都能去的地方里取自己最爱。"""
    S = X["spec"]
    ok = [a for a in X["options"] if all(a in S["avail"][j] for j in _others(S))]
    return tbest(X, lambda a: S["base"][S["target"]][a], ok or None)


def S_parity(X):
    k = X["spec"]["k"]
    m = 1 if k % 2 else 0
    return NA if m == k else lvl(X, m)


def S_mod3(X):
    k = X["spec"]["k"]
    return NA if k % 3 == k else lvl(X, k % 3)


def S_welfare(X):
    """大家一起去：所有人在该处的基础分之和最大（去不了的人记 0）。"""
    S = X["spec"]
    return tbest(X, lambda a: sum(S["base"][i].get(a, 0) for i in S["names"]))


def S_second_fav(X):
    S = X["spec"]
    r = sorted(X["options"], key=lambda a: -S["base"][S["target"]][a])
    return r[1]


def S_wsum_place(X):
    """不迭代：target 对每处的「基础分 + 喜欢去那儿的人（他人最爱）的同处分」= level-1 但锚只看他人可去处的最高分。"""
    S = X["spec"]
    t = S["target"]
    return tbest(X, lambda a: S["base"][t][a] + sum(S["w"][t][j] for j in _others(S) if a in S["avail"][j]))


# ───────────────────────── C 粗化族（层数全算，欲望算粗） ─────────────────────────
def _coarse_model(S, kind):
    base, w = S["base"], S["w"]
    if kind == "符号":
        nb = {i: {a: sorted(base[i].values()).index(v) for a, v in base[i].items()} for i in S["names"]}
        nw = {i: {j: (v > 0) - (v < 0) for j, v in w[i].items()} for i in S["names"]}
    elif kind == "只看人":
        nb = {i: {a: v / 100 for a, v in base[i].items()} for i in S["names"]}
        nw = w
    elif kind == "只看地":
        nb = base
        nw = {i: {j: v / 100 for j, v in w[i].items()} for i in S["names"]}
    elif kind == "只看最在意者":
        nb = base
        nw = {}
        for i in S["names"]:
            top = max((j for j in S["names"] if j != i), key=lambda j: abs(w[i][j]))
            nw[i] = {j: (w[i][j] if j == top else 0) for j in S["names"] if j != i}
    else:
        raise ValueError(kind)
    return {**S, "base": nb, "w": nw}


def C_coarse(kind):
    def r(X):
        S = X["spec"]
        M = _coarse_model(S, kind)
        P = iterate(M, S["k"])
        return argbest(X["options"], lambda a: U(M, S["target"], a, P[-2]))
    r.__name__ = f"C·{kind}"
    return r


def C_copy(X):
    """末步粗化：他人 k−1 层算准；target 去同处分最高（>0）者所在处，否则在避开负分者的地方取自己最爱。"""
    S = X["spec"]
    t = S["target"]
    p = iterate(S, S["k"] - 1)[-1]
    o = max(_others(S), key=lambda j: S["w"][t][j])
    if S["w"][t][o] > 0 and p[o] in X["options"]:
        return p[o]
    bad = {p[j] for j in _others(S) if S["w"][t][j] < 0}
    return tbest(X, lambda a: S["base"][t][a], _cands(X, bad))


# ───────────────────────── R1 新增（评审① F5，看正式数据前） ─────────────────────────
def D_asym(deep, m):
    """不对称深度：target 末步面对的剖面里，deep 取 k−1 层（算准），另一人只取 m 层（m ≤ k−2）。"""
    def r(X):
        S = X["spec"]
        k = S["k"]
        if k < 2 or m > k - 2:
            return NA
        o1, o2 = roles(S)
        dp = {"o1": o1, "o2": o2}[deep]
        sh = o2 if dp == o1 else o1
        P = iterate(S, k - 1)
        prof = {dp: P[k - 1][dp], sh: P[m][sh]}
        return argbest(X["options"], lambda a: U(S, S["target"], a, prof))
    r.__name__ = f"D·不对称{deep}精另一人{m}层"
    return r


def D_period(X):
    """周期外推：把他人的 k−3 层当 k−1 层（两步周期），target 对之取最优反应。"""
    S = X["spec"]
    k = S["k"]
    if k < 3:
        return NA
    P = iterate(S, k - 3)
    return argbest(X["options"], lambda a: U(S, S["target"], a, P[-1]))


def C_onlyT(X):
    """他人只在乎 target：他人之间的同处分置 0，层数全算（target 用真规格）。"""
    S = X["spec"]
    t = S["target"]
    w = {i: ({j: (v if (i == t or j == t) else 0) for j, v in S["w"][i].items()}) for i in S["names"]}
    return topk(X, model={**S, "w": w})


def _block_order(X):
    body = X["text"].split("\n")[2:]
    order = []
    for s in body:
        for n in X["spec"]["names"]:
            if s.startswith(n) and n not in order:
                order.append(n)
    return order + [n for n in X["spec"]["names"] if n not in order]


def X_nash(X):
    """纳什捷径：枚举纯策略纳什均衡，取 target 效用最高者的 target 行动；无均衡答选项首个。"""
    S = X["spec"]
    N = S["names"]
    best = None
    for a0 in S["avail"][N[0]]:
        for a1 in S["avail"][N[1]]:
            for a2 in S["avail"][N[2]]:
                prof = dict(zip(N, (a0, a1, a2)))
                if all(U(S, i, prof[i], prof) >= max(U(S, i, b, prof) for b in S["avail"][i]) for i in N):
                    u = U(S, S["target"], prof[S["target"]], prof)
                    if best is None or u > best[0]:
                        best = (u, prof[S["target"]])
    return best[1] if best and best[1] in X["options"] else X["options"][0]


def X_seq(rev):
    """轮流更新：按正文块序（rev 则逆序）逐人更新，后更新者看得到本轮已更新者，迭代 k 轮。"""
    def r(X):
        S = X["spec"]
        order = _block_order(X)
        if rev:
            order = order[::-1]
        p = {i: L0(S, i) for i in S["names"]}
        for _ in range(S["k"]):
            for i in order:
                p[i] = BR(S, i, p)
        return p[S["target"]]
    r.__name__ = "X·轮流更新" + ("(逆块序)" if rev else "(块序)")
    return r


def Sp_wrap(name, f):
    """S′：先用生成器先验排除 level-(k−1)，再在剩下的选项上套表层规则 f。"""
    def r(X):
        c = _cands(X, {lvl(X, X["spec"]["k"] - 1)})
        a = f({**X, "options": c})
        if a == NA:
            return NA
        return a if a in c else c[0]
    r.__name__ = "S′·" + name.split("·", 1)[1]
    return r


# ───────────────────────── 参照 ─────────────────────────
def REF(X):
    return topk(X)


# ───────────────────────── 注册表 ─────────────────────────
def _reg(fs):
    return {f.__name__ if f.__name__.startswith(("D", "S", "C", "R", "F")) else f.__name__: f for f in fs}


F0_RULES = {"F0·选项首个": F0_first, "F0·只答0层": F0_L0}
D_RULES = {}
for d in (1, 2, 3, 4):
    f = D_trunc(d)
    D_RULES[f.__name__] = f
for d in (1, 2, 3):
    for who in ("T", "o1", "o2"):
        f = D_skip(d, who)
        D_RULES[f.__name__] = f
for who in ("o1", "o2"):
    for mk in (D_freeze, D_absent):
        f = mk(who)
        D_RULES[f.__name__] = f
D_RULES["D·以己度人(喜好)"] = D_ego
D_RULES["D·以己度人(态度)"] = D_ego_w
D_RULES["D·顶层对0层"] = D_k_minus_top
DP_RULES = {}
for kind in ("最不喜欢", "都去T最爱", "选项首个"):
    f = Dp_anchor(kind)
    DP_RULES[f.__name__] = f
DP_RULES["D′·0层锚=均匀随机"] = Dp_uniform
R_RULES = {"R-a·排除k−1抛硬币": R_a, "R-b·计数最少": R_b, "R-c·对k−2比一次": R_c, "R-d·文本序": R_d,
           "R-e·排除k−1与k−2": R_e, "R-f·出现最少": R_f, "R-g·锦标赛": R_g}
S_RULES = {"S·最不喜欢": S_least, "S·中间喜欢": S_mid, "S·第二喜欢": S_second_fav,
           "S·提及最多": S_mention_most, "S·只提一次": S_once, "S·跟最喜欢的人": S_friend,
           "S·躲最讨厌的人": S_avoid, "S·没人去处": S_empty, "S·人多处": S_crowd, "S·保守maximin": S_maximin,
           "S·乐观maximax": S_maximax, "S·最大数字": S_bigw, "S·缺席处去": S_absent_go, "S·缺席处避": S_absent_avoid,
           "S·奇偶层": S_parity, "S·模3层": S_mod3, "S·大家一起": S_welfare, "S·可去即算": S_wsum_place}
for i in range(3):
    f = S_pos(i)
    S_RULES[f.__name__] = f
C_RULES = {}
for kind in ("符号", "只看人", "只看地", "只看最在意者"):
    f = C_coarse(kind)
    C_RULES[f.__name__] = f
C_RULES["C·末步跟人躲人"] = C_copy
# R1（评审① F5）
for deep in ("o1", "o2"):
    for m in (0, 1, 2):
        f = D_asym(deep, m)
        D_RULES[f.__name__] = f
D_RULES["D·周期外推(顶层对k−3层)"] = D_period
C_RULES["C·他人只在乎T"] = C_onlyT
X_RULES = {"X·纳什均衡": X_nash}
for rev in (False, True):
    f = X_seq(rev)
    X_RULES[f.__name__] = f
SP_RULES = {}
for nm, f in S_RULES.items():
    g = Sp_wrap(nm, f)
    SP_RULES[g.__name__] = g

FAMILIES = {"F0": F0_RULES, "D": D_RULES, "D′": DP_RULES, "R": R_RULES, "S": S_RULES, "S′": SP_RULES,
            "X": X_RULES, "C": C_RULES}
# 评审① F8：只依赖 target 低层行动、按构造成对必为 0 的规则（k ≥ 2 时），不计入覆盖面
CONSTRUCTIVE_ZERO = [n for n in D_RULES if n.startswith("D·截到")] + ["D·顶层对0层", "S·奇偶层", "S·模3层",
                                                                     "S′·奇偶层", "S′·模3层"]


def run_all_rules(X):
    out = {}
    for fam, rs in FAMILIES.items():
        for name, f in rs.items():
            try:
                a = f(X)
            except Exception:  # 规则崩溃 = 答第一个选项
                a = None
            out[name] = a if (a in X["options"] or a == NA) else X["options"][0]
    out["REF·完整求解"] = REF(X)
    return out


GATE_RULES = {**D_RULES, **C_RULES}


def gate_ok(XA, gA, XB, gB):
    """承重门（只作诊断；readme 七-3 / 修订 R1：进过门的族在该轮不作证据）：删层族 D 与粗化族 C 的每条适用变体都不能把这一对两版都答对。返回 (是否通过, 违门的规则)。"""
    bad = []
    for name, f in GATE_RULES.items():
        a = f(XA)
        if a == NA:
            continue
        if a == gA and f(XB) == gB:
            bad.append(name)
    return not bad, bad
