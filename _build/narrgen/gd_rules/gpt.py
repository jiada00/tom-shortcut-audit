"""G-d · GPT（codex，--pro）外审规则，照 review/gd_gpt.md 的算法逐条编码。只用 story / question / options。
rule_g1 = 第 1 条组合分派；rule_g2…rule_g8 = 各条独立规则（无合格行时返回 options[0]）。"""
import re


def _setup(story, question):
    lines = [l.strip() for l in story.splitlines()]
    cast = next(l for l in lines if l.startswith("人物："))[3:].rstrip("。").split("、")
    P = "(?:" + "|".join(re.escape(c) for c in sorted(cast, key=len, reverse=True)) + ")"
    L = f"{P}(?:、{P})*"
    C = re.findall(P + "(?=以为)", question)
    m = re.search(r"第(\d+)日", question)
    cut = int(m.group(1)) if m else 10 ** 9
    rows = []
    for ln, l in enumerate(lines):
        mm = re.match(r"^(?:回头说)?第(\d+)日，(.*)$", l)
        if not mm:
            continue
        d, s = int(mm.group(1)), mm.group(2)
        if d > cut:
            continue
        rows.append((d, ln, s))
    return dict(P=P, L=L, C=C, rows=rows)


def _v(s, options):
    for o in options:
        if o in s:
            return o
    return None


def _names(E, s):
    return set(re.findall(E["P"], s))


def _take(E, s, pats):
    for p in pats:
        m = re.search(_exp(E, p), s)
        if m:
            return re.findall(E["P"], m.group(1))
    return []


def _exp(E, p):
    return p.replace("(L)", f"({E['L']})")


def _prefix_only(H, X):
    flags = [x in H for x in X]
    seen_false = False
    for f in flags:
        if not f:
            seen_false = True
        elif seen_false:
            return False
    return True


def _best(cands):
    if not cands:
        return None
    return max(cands)[2]


# ── 各条筛选器：返回合格行 [(d, ln, v)] ──
def f2(E, options):
    C, out = E["C"], []
    if not C:
        return out
    t = C[-1]
    for d, ln, s in E["rows"]:
        v = _v(s, options)
        if v is None or not set(C) <= _names(E, s) or t + "已经" not in s:
            continue
        H = _take(E, s, [r"当着(L)的面说起", r"(L)都在场"])
        if set(C[:-1]) <= set(H):
            out.append((d, ln, v))
    return out


def f3(E, options):
    C, out = E["C"], []
    pats = [r"帘子后头藏着(L)", r"帘后藏着(L)", r"帘后的(L)", r"(L)在帘子后头", r"(L)藏在帘子后头",
            r"(L)躲在柴房", r"柴房里躲着(L)", r"躲在柴房的(L)"]
    for d, ln, s in E["rows"]:
        v = _v(s, options)
        if v is None or not C or not set(C) <= _names(E, s) or not ("禀" in s or "柴房" in s):
            continue
        H = set(_take(E, s, pats))
        if _prefix_only(H, C) and C[-1] not in H:
            out.append((d, ln, v))
    return out


def f4(E, options):
    C, out = E["C"], []
    for d, ln, s in E["rows"]:
        v = _v(s, options)
        if v is None or len(C) < 2 or not set(C) <= _names(E, s):
            continue
        N = _names(E, s)
        ok = False
        if "故意" in s and "装" in s:
            A = set(_take(E, s, [r"(L)在堂上", r"(L)跟前", r"演给(L)看", r"(L)都在场", r"当着(L)的面装"]))
            H = set(_take(E, s, [r"(L)躲在屏风后", r"屏风后的(L)", r"屏风后头躲着(L)"]))
            ok = (C[-1] in N - A - H and C[-2] in A and set(C[:-1]) <= A | H and _prefix_only(H, C[:-1]))
        if not ok and "当场" in s and "信物" in s:
            ok = re.search(re.escape(C[-1]) + "(?:亮出|把一件信物|当着)", s) is not None
        if ok:
            out.append((d, ln, v))
    return out


_F5 = [("收到", 1, 0, 1), ("拿到的信", 3, 0, 1), ("那封托", 0, 2, 0), ("捎信，半路", 1, 2, 0), ("半路拆了", 2, 3, 0),
       ("写信给", 0, 1, 0)]


def f5(E, options):
    C, out = E["C"], []
    for d, ln, s in E["rows"]:
        if "半路拆" not in s or not C or not set(C) <= _names(E, s):
            continue
        ns = re.findall(E["P"], s)
        qs = re.findall("「([^」]*)」", s)
        if len(qs) != 2:
            continue
        hit = next((r for r in _F5 if r[0] in s), None)
        if hit is None:
            continue
        _, wi, ri, oi = hit
        if wi >= len(ns) or ri >= len(ns):
            continue
        W, R = ns[wi], ns[ri]
        Eset = {W, R}
        if C[-1] not in Eset or not _prefix_only(_names(E, s) - Eset, C):
            continue
        first = next((c for c in C if c in Eset), None)
        q = qs[oi] if first == W else qs[1 - oi]
        v = _v(q, options)
        if v is not None:
            out.append((d, ln, v))
    return out


def f6(E, options):
    C, P, out = E["C"], E["P"], []
    for d, ln, s in E["rows"]:
        v = _v(s, options)
        if v is None or not C or not set(C) <= _names(E, s) or "故意说" not in s:
            continue
        m = re.search(f"窗下躲着({P})偷听|({P})(?:一躲到|躲到了|躲在)窗下", s)
        m2 = re.search(f"({P})和({P})", s)
        if not m or not m2:
            continue
        h = m.group(1) or m.group(2)
        T = {m2.group(1), m2.group(2)}
        if h in C and set(C[C.index(h) + 1:]) <= T:
            out.append((d, ln, v))
    return out


_F7 = ["{a}派人去{v}等{b}", "{b}一到{v}，就有{a}派去", "{b}{v}出城时，{a}托的人", "{a}托人{v}在城门口候着{b}",
       "{a}让人在{v}守着，专等{b}", "给{b}送行的人，{a}早吩咐了{v}到", "{a}叫人{v}去给{b}送行"]


def f7(E, options):
    C, out = E["C"], []
    if len(C) < 3:
        return out
    a, b = C[-2], C[-1]
    for d, ln, s in E["rows"]:
        v = _v(s, options)
        if v is None or not set(C) <= _names(E, s) or not ("挑拨" in s or "搬弄是非" in s):
            continue
        if not any(t.format(a=a, b=b, v=v) in s for t in _F7):
            continue
        H = set(_take(E, s, [r"门外的(L)", r"(L)在门外听着"]))
        if C[-3] not in H and _prefix_only(H, C[:-2]):
            out.append((d, ln, v))
    return out


def f8(E, options):
    C, P, out = E["C"], E["P"], []
    if len(C) != 3:
        return out
    h, a, b = (re.escape(x) for x in C)
    pats = [f"{b}把{a}错认作", f"{a}被{b}错认作", f"{a}被{b}拉住", f"{a}耳朵——{b}认错了人",
            f"{b}要找的是他，却拉住了{a}", f"{b}要找{P}，却拉住了{a}"]
    for d, ln, s in E["rows"]:
        v = _v(s, options)
        if v is None or not set(C) <= _names(E, s):
            continue
        if "将错就错" in s and C[0] + "在一旁" in s and any(re.search(p, s) for p in pats):
            out.append((d, ln, v))
    return out


def _single(f):
    def r(story, question, options):
        E = _setup(story, question)
        return _best(f(E, options)) or options[0]
    return r


rule_g2, rule_g3, rule_g4, rule_g5, rule_g6, rule_g7, rule_g8 = (_single(f) for f in (f2, f3, f4, f5, f6, f7, f8))


def rule_g1(story, question, options):
    E = _setup(story, question)
    for f in (f2, f3, f8, f4, f5, f7, f6):
        b = _best(f(E, options))
        if b is not None:
            return b
    return options[0]
