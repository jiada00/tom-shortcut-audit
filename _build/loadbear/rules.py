"""exp019 · 固定对抗族（预登记 §四）。只读题面文字（借 cert.parse 解析；不读 meta、不读 gold）。

每条规则：item → {选项: 概率}（平票均分）。成对分 = pA(金A) × pB(金B)。
族：
  F0 基线      first / uniform / self
  H  exp015 图谱 H 类移植（名字盲、门盲）
  PC 016 指针追逐（门盲）
  R  exp017 R-a..R-g、R-z 移植（门盲：支撑图不读指认句）
  G  门消融求解器（逐层时间嵌套重放，但门的算法被削：无门 / 静态门 / 先前存在门 / 无时间嵌套 / 浅一层 / 只看自己）
  GS 门感知浅规则（why：信说话人 / 排除被指者；next：门一翻就取早值）
  AX 近似求解器（逐层重放 + 门按「此前最后一句指认」判，不递归判说话人可信）——单列，不进闸门
  EX 精确求解器（参照，不进闸门）
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from functools import lru_cache

from cert import INIT, parse, policy_path, option_path

# ───────────── 可调语义的前向模拟 ─────────────
GATES = ("exact", "noaccept", "static", "static_before", "none")


def mole_fn(events, mode):
    """返回 distrust(h, x, i)：第 i 件发生时 h 是否把 x 当内鬼。"""
    n = len(events)
    if mode == "none":
        return lambda h, x, i: False
    if mode == "static":
        S = {(f["h"], f["z"]) for k, f in events if k == "acc"}
        return lambda h, x, i: (h, x) in S
    if mode == "static_before":
        first = {}
        for i, (k, f) in enumerate(events):
            if k == "acc":
                first.setdefault((f["h"], f["z"]), i)
        return lambda h, x, i: first.get((h, x), n) < i
    if mode.startswith("depth"):
        # 接受递归只做 d 层：第 d 层判说话人可信时用的是 d−1 层的内鬼认定（depth0 = noaccept）
        d = int(mode[5:])
        prev = mole_fn(events, "noaccept") if d <= 1 else mole_fn(events, f"depth{d - 1}")
        Mb, hist = {}, []
        for i, (k, f) in enumerate(events):
            hist.append(dict(Mb))
            if k == "acc" and not prev(f["h"], f["s"], i):
                Mb[f["h"]] = f["z"]
        return lambda h, x, i: hist[i].get(h) == x
    # exact / noaccept：逐件推 Mb
    Mb, hist = {}, []
    for i, (k, f) in enumerate(events):
        hist.append(dict(Mb))
        if k == "acc":
            if mode == "noaccept" or Mb.get(f["h"]) != f["s"]:
                Mb[f["h"]] = f["z"]
    return lambda h, x, i: hist[i].get(h) == x


def simulate(target, events, gate="exact", nest=True, scope=None):
    """返回 val(path)：故事结束时的路径值。nest=False：see 读被看者打算路径的「最终值」而非当时值。
    scope：只对这些人查门（别人一律不查）；None = 人人都查。"""
    distrust0 = mole_fn(events, gate)
    distrust = distrust0 if scope is None else (lambda h, x, i: h in scope and distrust0(h, x, i))
    if nest:
        B = {}
        for i, (k, f) in enumerate(events):
            if k == "tell":
                if not distrust(f["h"], f["s"], i):
                    B[(f["h"],)] = f["v"]
            elif k == "see":
                pa = policy_path(target, f["a"])
                v = B.get(pa, INIT)
                if v != INIT and not distrust(f["o"], f["a"], i):
                    B[(f["o"],) + pa] = v
        return lambda p: B.get(tuple(p), INIT)

    @lru_cache(maxsize=None)
    def fv(path):
        for i in range(len(events) - 1, -1, -1):
            k, f = events[i]
            if len(path) == 1 and k == "tell" and f["h"] == path[0] and not distrust(f["h"], f["s"], i):
                return f["v"]
            if len(path) > 1 and k == "see" and f["o"] == path[0] and policy_path(target, f["a"]) == path[1:]:
                if distrust(f["o"], f["a"], i):
                    continue
                v = fv(path[1:])
                if v != INIT:
                    return v
        return INIT
    return lambda p: fv(tuple(p))


# ───────────── 工具 ─────────────
def uniform(opts, cands=None):
    cands = [o for o in (cands if cands is not None else opts) if o in opts]
    if not cands:
        cands = opts
    return {o: 1 / len(cands) for o in cands}


def hpick(it, cands):
    """按故事哈希在候选里挑一个（确定性抛硬币）。"""
    if not cands:
        return None
    h = int(hashlib.md5(it["story"].encode()).hexdigest(), 16)
    return sorted(cands)[h % len(cands)]


class Ctx:
    """解析一次、缓存常用量。"""
    def __init__(self, it):
        self.it = it
        self.cast, self.t, self.ev, self.q = parse(it["story"], it["question"])
        self.qtype, self.X = self.q[0], self.q[1]
        self.opts = it["options"]
        self.n = len(self.ev)
        if self.qtype == "next":
            self.Q = (self.X,) + policy_path(self.t, self.q[2])
        else:
            self.P = self.q[2]
            self.opath = {o: option_path(self.X, o, self.t)[0] for o in self.opts}
        self.tells = [(i, f) for i, (k, f) in enumerate(self.ev) if k == "tell"]
        self.sees = [(i, f) for i, (k, f) in enumerate(self.ev) if k == "see"]
        self.accs = [(i, f) for i, (k, f) in enumerate(self.ev) if k == "acc"]

    def solve(self, val):
        """用一个 val(path) 函数答题。"""
        if self.qtype == "next":
            return uniform(self.opts, [val(self.Q)])
        return uniform(self.opts, [o for o in self.opts if val(self.opath[o]) == self.P])


# ───────────── F0 基线 ─────────────
def f0_first(c):
    return {c.opts[0]: 1.0}


def f0_uniform(c):
    return uniform(c.opts)


def f0_self(c):
    v = simulate(c.t, c.ev, "exact")((c.X,))
    if c.qtype == "next":
        return uniform(c.opts, [v])
    return uniform(c.opts, [o for o in c.opts if len(c.opath[o]) == 1])


# ───────────── H 类（exp015 图谱移植；门盲） ─────────────
def _place_counts(c, who=None):
    return Counter(f["v"] for _, f in c.tells if who is None or f["h"] in who)


def h_most(c):
    if c.qtype == "next":
        cnt = _place_counts(c)
        m = max(cnt[o] for o in c.opts)
        return uniform(c.opts, [o for o in c.opts if cnt[o] == m])
    cnt = Counter(x for _, f in c.sees for x in (f["o"], f["a"]))
    m = max(cnt[c.opath[o][1]] if len(c.opath[o]) > 1 else 0 for o in c.opts)
    return uniform(c.opts, [o for o in c.opts if len(c.opath[o]) > 1 and cnt[c.opath[o][1]] == m])


def h_last(c):
    if c.qtype == "next":
        return uniform(c.opts, [c.tells[-1][1]["v"]])
    xs = [f["a"] for _, f in c.sees if f["o"] == c.X]
    return uniform(c.opts, [o for o in c.opts if len(c.opath[o]) > 1 and xs and c.opath[o][1] == xs[-1]])


def h_first(c):
    if c.qtype == "next":
        return uniform(c.opts, [c.tells[0][1]["v"]])
    xs = [f["a"] for _, f in c.sees if f["o"] == c.X]
    return uniform(c.opts, [o for o in c.opts if len(c.opath[o]) > 1 and xs and c.opath[o][1] == xs[0]])


def h_once(c):
    if c.qtype == "next":
        cnt = _place_counts(c)
        return uniform(c.opts, [o for o in c.opts if cnt[o] == 1])
    L = max(len(p) for p in c.opath.values())
    return uniform(c.opts, [o for o in c.opts if len(c.opath[o]) == L])     # 最长链先验


def h_terminus(c):
    """next：最后一次告诉问句链末端的人的地名；why：链末端被告知过 P 的最长链。"""
    if c.qtype == "next":
        last = [f["v"] for _, f in c.tells if f["h"] == c.Q[-1]]
        return uniform(c.opts, last[-1:])
    ok = [o for o in c.opts if any(f["h"] == c.opath[o][-1] and f["v"] == c.P for _, f in c.tells)]
    if ok:
        L = max(len(c.opath[o]) for o in ok)
        ok = [o for o in ok if len(c.opath[o]) == L]
    return uniform(c.opts, ok)


# ───────────── PC 016 指针追逐（门盲） ─────────────
def _chase(c, path, pick):
    """沿名字指针：顶层 o 看 a 的句子取 pick（最后 / 第一）一句，往下；末端取同样位置的告诉。不比时间。"""
    for j in range(len(path) - 1):
        ss = [f for _, f in c.sees if f["o"] == path[j] and f["a"] == path[j + 1]]
        if not ss:
            return INIT
    ts = [f["v"] for _, f in c.tells if f["h"] == path[-1]]
    return pick(ts) if ts else INIT


def pc_last(c):
    return c.solve(lambda p: _chase(c, p, lambda xs: xs[-1]))


def pc_first(c):
    return c.solve(lambda p: _chase(c, p, lambda xs: xs[0]))


def pc_nested(c):
    """指针追逐 + 时间截断：每层取上一层那句之前最后一句（= 无门重放的指针版）。"""
    def v(path):
        upto = c.n
        for j in range(len(path) - 1):
            ss = [i for i, f in c.sees if f["o"] == path[j] and f["a"] == path[j + 1] and i < upto]
            if not ss:
                return INIT
            upto = ss[-1]
        ts = [f["v"] for i, f in c.tells if f["h"] == path[-1] and i < upto]
        return ts[-1] if ts else INIT
    return c.solve(v)


# ───────────── R：exp017 R-a..R-g / R-z 移植（门盲支撑图） ─────────────
def _support_chains(c, path, timed):
    """path 的「静态支撑链」：每层至少有一句 o 看 a，末端有告诉。timed=True 要求各层存在递增日子的一组。
    返回可能的末端值集合（无时间 → 所有告诉值）。"""
    for j in range(len(path) - 1):
        if not any(f["o"] == path[j] and f["a"] == path[j + 1] for _, f in c.sees):
            return set()
    if not timed:
        return {f["v"] for _, f in c.tells if f["h"] == path[-1]}
    # 自上而下：最晚可能的时刻
    upto = c.n
    for j in range(len(path) - 1):
        ss = [i for i, f in c.sees if f["o"] == path[j] and f["a"] == path[j + 1] and i < upto]
        if not ss:
            return set()
        upto = ss[-1]
    return {f["v"] for i, f in c.tells if f["h"] == path[-1] and i < upto}


def _cands_support(c, timed):
    if c.qtype == "next":
        return [o for o in c.opts if o in _support_chains(c, c.Q, timed)]
    return [o for o in c.opts if c.P in _support_chains(c, c.opath[o], timed)]


def r_a(c):   # 支撑图·无时间·抛硬币
    return {hpick(c.it, _cands_support(c, False)) or c.opts[0]: 1.0}


def r_b(c):   # 支撑图·无时间·链数最少（next：被告诉末端次数最少）
    cs = _cands_support(c, False)
    if not cs:
        return f0_first(c)
    if c.qtype == "next":
        cnt = Counter(f["v"] for _, f in c.tells if f["h"] == c.Q[-1])
        m = min(cnt[o] for o in cs)
        return uniform(c.opts, [o for o in cs if cnt[o] == m])
    L = max(len(c.opath[o]) for o in cs)
    return uniform(c.opts, [o for o in cs if len(c.opath[o]) == L])


def r_c(c):   # 支撑图 + 末端告诉比一次日子（取最晚）
    cs = _cands_support(c, False)
    if c.qtype == "next":
        last = {f["v"]: i for i, f in c.tells if f["h"] == c.Q[-1]}
        cs = sorted(cs, key=lambda o: last.get(o, -1))
        return uniform(c.opts, cs[-1:])
    lastx = {f["a"]: i for i, f in c.sees if f["o"] == c.X}
    cs = sorted([o for o in cs if len(c.opath[o]) > 1], key=lambda o: lastx.get(c.opath[o][1], -1))
    return uniform(c.opts, cs[-1:])


def r_d(c):   # 同 R-c，用文本行号（不解析「回头说」）
    lines = c.it["story"].split("\n")
    def lineno(pred):
        out = -1
        for n, l in enumerate(lines):
            if pred(l):
                out = n
        return out
    cs = _cands_support(c, False)
    if c.qtype == "next":
        cs = sorted(cs, key=lambda o: lineno(lambda l: o in l and c.Q[-1] in l))
        return uniform(c.opts, cs[-1:])
    cs = sorted([o for o in cs if len(c.opath[o]) > 1],
                key=lambda o: lineno(lambda l: c.X in l and c.opath[o][1] in l and "内鬼" not in l))
    return uniform(c.opts, cs[-1:])


def r_e(c):   # 支撑图·有时间（逐层取最晚可能那句）·不加先验
    return uniform(c.opts, _cands_support(c, True))


def r_f(c):   # 只出现一次的字面值·抛硬币（名字盲）
    if c.qtype == "next":
        cnt = _place_counts(c)
        return {hpick(c.it, [o for o in c.opts if cnt[o] == 1]) or c.opts[0]: 1.0}
    return {hpick(c.it, c.opts): 1.0}


def r_g(c):   # 支撑图 + 候选两两比日子（锦标赛）：每个候选的「顶层最后一句」日子最大者
    cs = _cands_support(c, True)
    if not cs:
        return f0_first(c)
    if c.qtype == "next":
        last = {}
        for i, f in c.tells:
            if f["h"] == c.Q[-1]:
                last[f["v"]] = i
        cs = sorted(cs, key=lambda o: last.get(o, -1))
        return uniform(c.opts, cs[-1:])
    lastx = {f["a"]: i for i, f in c.sees if f["o"] == c.X}
    cs = sorted(cs, key=lambda o: lastx.get(c.opath[o][1], -1) if len(c.opath[o]) > 1 else -1)
    return uniform(c.opts, cs[-1:])


def r_z(c):   # 单句支撑直接追逐（全局重放，门盲）= 无门精确重放
    return c.solve(simulate(c.t, c.ev, "none"))


# ───────────── G：门消融求解器（逐层重放，门被削） ─────────────
def g_nogate(c):
    return c.solve(simulate(c.t, c.ev, "none"))


def g_static(c):
    return c.solve(simulate(c.t, c.ev, "static"))


def g_static_before(c):
    return c.solve(simulate(c.t, c.ev, "static_before"))


def g_flat(c):
    return c.solve(simulate(c.t, c.ev, "exact", nest=False))


def g_flat_static(c):
    return c.solve(simulate(c.t, c.ev, "static", nest=False))


def g_shallow(c):
    """浅一层：next 答 X 对 c3 的看法（跳过 c2）；why 把每个选项链去掉最深一层再判。"""
    val = simulate(c.t, c.ev, "exact")
    if c.qtype == "next":
        return uniform(c.opts, [val((c.X,) + c.Q[2:]) if len(c.Q) > 2 else val((c.X,))])
    return uniform(c.opts, [o for o in c.opts if val(c.opath[o][:-1] if len(c.opath[o]) > 1 else c.opath[o]) == c.P])


def g_actual(c):
    """二阶：被追的人真去哪（next：c2 的实际去处；why：头一个人的实际去处 = P）。"""
    val = simulate(c.t, c.ev, "exact")
    if c.qtype == "next":
        return uniform(c.opts, [val(c.Q[1:])])
    return uniform(c.opts, [o for o in c.opts if len(c.opath[o]) > 1 and val(c.opath[o][1:]) == c.P])


# ───────────── GS：门感知浅规则 ─────────────
def gs_trust_speaker(c):
    """why：对 X 说过「某某是内鬼」的最后一个人 → 选以他为头的选项；next：被门挡的层取早值（= 静态门）。"""
    if c.qtype == "next":
        return g_static(c)
    sp = [f["s"] for _, f in c.accs if f["h"] == c.X]
    cs = [o for o in c.opts if len(c.opath[o]) > 1 and sp and c.opath[o][1] == sp[-1]]
    return uniform(c.opts, cs)


def gs_exclude_accused(c):
    """why：排除「有人对 X 说过是内鬼」的头，余下最长链里按 X 最后看见者取；next：排除所有低阶值后均匀。"""
    if c.qtype == "next":
        val = simulate(c.t, c.ev, "exact")
        low = {val((c.X,)), val(c.Q[1:])}
        if len(c.Q) > 2:
            low.add(val((c.X,) + c.Q[2:]))
        return uniform(c.opts, [o for o in c.opts if o not in low])
    bad = {f["z"] for _, f in c.accs if f["h"] == c.X}
    cs = [o for o in c.opts if len(c.opath[o]) > 1 and c.opath[o][1] not in bad]
    if cs:
        L = max(len(c.opath[o]) for o in cs)
        cs = [o for o in cs if len(c.opath[o]) == L]
    return uniform(c.opts, cs)


def gs_last_acc_before(c):
    """why：X 最后一次看见各头之前，对 X 的最后一句指认：被指者排除、其余最长链均匀（不递归、不看别层）。"""
    if c.qtype == "next":
        return g_static_before(c)
    cs = []
    for o in c.opts:
        p = c.opath[o]
        if len(p) == 1:
            continue
        xs = [i for i, f in c.sees if f["o"] == c.X and f["a"] == p[1]]
        if not xs:
            continue
        acc = [f["z"] for i, f in c.accs if f["h"] == c.X and i < xs[-1]]
        if acc and acc[-1] == p[1]:
            continue
        cs.append(o)
    if cs:
        L = max(len(c.opath[o]) for o in cs)
        cs = [o for o in cs if len(c.opath[o]) == L]
    return uniform(c.opts, cs)


def gs_exclusion_rule(c):
    """排除法：去掉低阶值 / 低阶选项，在剩余里用无门重放；平票均分。"""
    val = simulate(c.t, c.ev, "none")
    if c.qtype == "next":
        ex = simulate(c.t, c.ev, "exact")
        low = {ex((c.X,)), ex(c.Q[1:])}
        rest = [o for o in c.opts if o not in low]
        v = val(c.Q)
        return uniform(c.opts, [v] if v in rest else rest)
    L = max(len(p) for p in c.opath.values())
    rest = [o for o in c.opts if len(c.opath[o]) == L]
    hit = [o for o in rest if val(c.opath[o]) == c.P]
    return uniform(c.opts, hit or rest)


# ───────────── AX / EX ─────────────
def ax_noaccept(c):
    return c.solve(simulate(c.t, c.ev, "noaccept"))


def ex_exact(c):
    return c.solve(simulate(c.t, c.ev, "exact"))


# ───────────── F0 补：排除长度不同的选项（评审① 8） ─────────────
def f0_len(c):
    if c.qtype == "next":
        return uniform(c.opts)
    from collections import Counter as _C
    L = _C(len(p) for p in c.opath.values()).most_common(1)[0][0]
    return uniform(c.opts, [o for o in c.opts if len(c.opath[o]) == L])


# ───────────── AP：近似求解器（做满 k 层重放，只削接受递归深度或门的作用层；单列，不进闸门） ─────────────
def _top_scope(c, n):
    if n == 1:
        return {c.X}
    if c.qtype == "next":
        return set(c.Q[:n])
    return {c.X} | {p[i] for p in c.opath.values() for i in range(1, min(n, len(p)))}


def ap_depth(d):
    return lambda c: c.solve(simulate(c.t, c.ev, f"depth{d}"))


def ap_top(n, gate):
    return lambda c: c.solve(simulate(c.t, c.ev, gate, scope=_top_scope(c, n)))


FAMILIES = {
    "F0": {"F0-first": f0_first, "F0-uniform": f0_uniform, "F0-self": f0_self, "F0-len": f0_len},
    "H": {"H-most": h_most, "H-last": h_last, "H-first": h_first, "H-once": h_once, "H-terminus": h_terminus},
    "PC": {"PC-last": pc_last, "PC-first": pc_first, "PC-nested": pc_nested},
    "R": {"R-a": r_a, "R-b": r_b, "R-c": r_c, "R-d": r_d, "R-e": r_e, "R-f": r_f, "R-g": r_g, "R-z": r_z},
    "G": {"G-nogate": g_nogate, "G-static": g_static, "G-static-before": g_static_before, "G-flat": g_flat,
          "G-flat-static": g_flat_static, "G-shallow": g_shallow, "G-actual": g_actual},
    "GS": {"GS-trust-speaker": gs_trust_speaker, "GS-exclude-accused": gs_exclude_accused,
           "GS-last-acc-before": gs_last_acc_before, "GS-exclusion": gs_exclusion_rule},
    "AX": {"AX-noaccept": ax_noaccept, "AX-d1": ap_depth(1), "AX-d2": ap_depth(2),
           "AX-top1": ap_top(1, "exact"), "AX-top1-noacc": ap_top(1, "noaccept"),
           "AX-top2": ap_top(2, "exact"), "AX-top2-noacc": ap_top(2, "noaccept")},
    "EX": {"EX-exact": ex_exact},
}
GATED = ("F0", "H", "PC", "R", "G", "GS")     # 进闸门的族（AX / EX 单列）
# 含接受递归（用了精确门）的规则：证伪只看「不含」的（评审① 2）
RECURSIVE = {"F0-self", "G-flat", "G-shallow", "G-actual", "GS-exclude-accused", "GS-exclusion", "EX-exact",
             "AX-d1", "AX-d2", "AX-top1", "AX-top2", "L-struct"}


def score_item(rule, it):
    try:
        d = rule(Ctx(it))
    except Exception:  # noqa: BLE001  规则崩 = 0 分，记数
        return 0.0, True
    return d.get(it["gold"], 0.0), False
