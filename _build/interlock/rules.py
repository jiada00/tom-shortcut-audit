"""exp017 · 本实验新写的规则族：F5（H 类）、F6（指针追逐，文本版 + 结构版）、F7（R1 字面）。

文本规则只读 story / question / options；结构版 F6 读事件规格里的人名集合与 σ（不读点边表）。
每条规则签名：rule(item_version_dict) -> 答案；item_version_dict 是 jsonl 里的 rec["A"] / rec["B"]。
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tpl as T  # noqa: E402

SENT_RE = re.compile(r"^(回头说)?第(\d+)日，(.*)。$")
ALIASES = sorted(T.ALIAS.items(), key=lambda kv: -len(kv[1]))


def normalize(text):
    """别称 → 字面（规则作者可以照前言 / 常识做到）。"""
    for lit, al in ALIASES:
        text = text.replace(al, lit)
    return text


def _sigma_rx(cast):
    nm = "(" + "|".join(map(re.escape, cast)) + ")"
    out = []
    for shape, phs in T.SIGMA_PH.items():
        for ph in phs:
            out.append((shape, re.compile(re.escape(ph).replace(re.escape("{a}"), nm).replace(re.escape("{b}"), nm))))
    return out


def tparse(X, norm=True):
    """文本解析：每句的日子、人名（按出现位置）、地名（按出现位置）、σ 人名、是否回叙；chrono 序。"""
    story = X["story"]
    lines = story.split("\n")
    cast = next(l for l in lines if l.startswith("人物："))[3:].rstrip("。").split("、")
    opts = X["options"]
    srx = _sigma_rx(cast)
    sents = []
    for ti, l in enumerate(x for x in lines if SENT_RE.match(x)):
        m = SENT_RE.match(l)
        raw = m.group(3)
        body = normalize(raw) if norm else raw
        sig, body_ns = None, body
        for shape, rx in srx:
            mm = rx.search(body)
            if mm:
                sig = [mm.group(1)] if shape == "single" else [mm.group(1), mm.group(2)]
                body_ns = body[:mm.start()] + "Σ" + body[mm.end():]
                break
        names = [c for _, c in sorted((mm.start(), c) for c in cast for mm in re.finditer(re.escape(c), body_ns))]
        vals = [v for _, v in sorted((mm.start(), v) for v in opts for mm in re.finditer(re.escape(v), body))]
        lit = [v for v in opts if v in raw]
        als = [v for v in opts if T.ALIAS[v] in raw]
        sents.append(dict(ti=ti, day=int(m.group(2)), flash=bool(m.group(1)), raw=raw, body=body, names=names,
                          nameset=set(names) | set(sig or []), vals=vals, sigma=sig, lit=lit, als=als))
    q = X["question"]
    chain = [x for x in re.match(r"^到第\d+日为止，(.*)碰头的地方是哪儿？$", q).group(1).split("以为") if x]
    chrono = sorted(sents, key=lambda s: (s["day"], s["ti"]))
    return dict(cast=cast, sents=sents, chrono=chrono, chain=chain, options=opts)


def _first(xs, d=None):
    return xs[0] if xs else d


def _last(xs, d=None):
    return xs[-1] if xs else d


# ───────────────────────── F5：H 类 ─────────────────────────
def f5_rules(P):
    S, C, O = P["sents"], P["chrono"], P["options"]
    allv = [v for s in S for v in s["vals"]]
    cnt = Counter(allv)
    once = [v for v in allv if cnt[v] == 1]
    lit_s = [s for s in S if s["vals"] and s["sigma"] is None]
    lit_c = [s for s in C if s["vals"] and s["sigma"] is None]
    return {
        "F5·首个地名": _first(allv, O[0]),
        "F5·末个地名": _last(allv, O[0]),
        "F5·最多": cnt.most_common(1)[0][0] if cnt else O[0],
        "F5·只出现一次的首个": _first(once, O[0]),
        "F5·只出现一次的末个": _last(once, O[0]),
        "F5·文本末个字面句": _last(_last(lit_s, {}).get("vals", []), O[0]),
        "F5·时间末个字面句": _last(_last(lit_c, {}).get("vals", []), O[0]),
        "F5·时间首个字面句": _last(_first(lit_c, {}).get("vals", []), O[0]),
        "F5·末个读时句前一字面句": _prev_lit_before_last_sigma(C, O),
        "F5·首个读时句前一字面句": _prev_lit_before_first_sigma(C, O),
    }


def _prev_lit_before_last_sigma(C, O):
    idx = [i for i, s in enumerate(C) if s["sigma"]]
    if not idx:
        return O[0]
    for s in reversed(C[:idx[-1]]):
        if s["vals"] and not s["sigma"]:
            return s["vals"][-1]
    return O[0]


def _prev_lit_before_first_sigma(C, O):
    idx = [i for i, s in enumerate(C) if s["sigma"]]
    if not idx:
        return O[0]
    for s in reversed(C[:idx[0]]):
        if s["vals"] and not s["sigma"]:
            return s["vals"][-1]
    return O[0]


# ───────────────────────── F6：指针追逐 ─────────────────────────
def _match(s, path, mode):
    if mode == "set":
        return set(path) <= s["nameset"]
    if mode == "head":
        return path[0] in s["nameset"]
    if mode in ("pos0", "pos1", "notfirst"):
        if not set(path) <= s["nameset"] or path[0] not in s["names"]:
            return False
        i = s["names"].index(path[0])
        return {"pos0": i == 0, "pos1": i == 1, "notfirst": i != 0}[mode]
    raise ValueError(mode)


def chase(C, path, upto, mode="set", pick="latest", depth=0, hops=None):
    cands = [i for i in range(upto) if _match(C[i], path, mode)]
    if not cands:
        return None
    i = cands[-1] if pick == "latest" else cands[0]
    s = C[i]
    if s["sigma"] and depth < 8:
        if hops is not None and depth + 1 >= hops:
            for t in reversed(C[:i]):          # 只追 1 跳：取读时句前最近的字面句
                if t["vals"] and not t["sigma"]:
                    return t["vals"][-1]
            return None
        return chase(C, s["sigma"], i, mode, pick, depth + 1, hops)
    return _last(s["vals"])


def f6_rules(P):
    C, O, Q = P["chrono"], P["options"], P["chain"]
    r = {}
    for mode in ("set", "head", "pos0", "pos1", "notfirst"):
        for pick in ("latest", "earliest"):
            r[f"F6·追逐[{mode},{pick}]"] = chase(C, Q, len(C), mode, pick) or O[0]
    r["F6·只追1跳"] = chase(C, Q, len(C), "set", "latest", hops=1) or O[0]
    # 不追 σ：最晚一句名字集合 ⊇ 问句链、且含字面值的句子
    cand = [s for s in C if set(Q) <= s["nameset"] and s["vals"] and not s["sigma"]]
    r["F6·不追σ取最晚字面"] = _last(cand[-1]["vals"]) if cand else O[0]
    return r


def struct_chase(specs, path, upto, pick="latest", depth=0):
    """结构版：读事件规格的人名集合与 σ（不读点边表）。specs 已按时间序。"""
    import core as Cm
    cands = [i for i in range(upto) if set(path) <= set(Cm.people_of(specs[i]))]
    if not cands:
        return None
    i = cands[-1] if pick == "latest" else cands[0]
    s = specs[i]
    if s.get("v") is None and depth < 8:
        return struct_chase(specs, s["sigma"], i, pick, depth + 1)
    return s["v"]


def f6_struct(X, Q):
    sp = X["specs"]
    O = X["options"]
    return {"F6·结构追逐[latest]": struct_chase(sp, Q, len(sp)) or O[0],
            "F6·结构追逐[earliest]": struct_chase(sp, Q, len(sp), "earliest") or O[0]}


# ───────────────────────── F7：R1 字面 ─────────────────────────
def f7_rules(P, raw_story):
    O = P["options"]
    lit = {v: raw_story.count(v) for v in O}
    als = {v: raw_story.count(T.ALIAS[v]) for v in O}
    only_lit = [v for v in O if lit[v] and not als[v]]
    only_als = [v for v in O if als[v] and not lit[v]]
    return {
        "F7·唯一字面": only_lit[0] if len(only_lit) == 1 else _first([v for v in O if lit[v]], O[0]),
        "F7·唯一别称": only_als[0] if len(only_als) == 1 else _first([v for v in O if als[v]], O[0]),
        "F7·字面最多": max(O, key=lambda v: lit[v]),
        "F7·别称最多": max(O, key=lambda v: als[v]),
        "F7·无字面": _first([v for v in O if not lit[v]], O[0]),
    }


def all_rules(X):
    P = tparse(X, norm=True)
    out = {}
    out.update(f5_rules(P))
    out.update(f6_rules(P))
    out.update(f6_struct(X, P["chain"]))
    out.update(f7_rules(P, X["story"]))
    return out


# ───────────────────────── F6 补：同形相邻取较早（评审① P1-3） ─────────────────────────
def chase_skiptwin(C, path, upto, depth=0):
    cands = [i for i in range(upto) if set(path) <= C[i]["nameset"]]
    if not cands:
        return None
    i = cands[-1]
    if i > 0 and C[i - 1]["nameset"] == C[i]["nameset"]:
        i -= 1
    s = C[i]
    if s["sigma"] and depth < 8:
        return chase_skiptwin(C, s["sigma"], i, depth + 1)
    return _last(s["vals"])


# ───────────────────────── F9 / F10：生成器先验（评审① P0-1 / P0-2 弹药，照评审脚本移植） ─────────────────────────
DEVKW = {"staged": "做戏|演了一出", "letter": "写信|送信", "pretend": "装作|装给人看", "intel": "禀报|要紧消息",
         "misaddr": "认错|门帘", "caught": "撞见"}
LAZYKW = "所知|打听来的|眼里|自己认定的那处|心里的碰头处"


def _devparse(X):
    out = []
    for s in X["sentences"]:
        d = int(re.search(r"第(\d+)日", s).group(1))
        k = next((k for k, p in DEVKW.items() if re.search(p, s)), None)
        if k is None:
            continue
        body = normalize(s)
        lazy = bool(re.search(LAZYKW, body))
        vals = [v for v in T.VALUES if v in body]
        if k == "letter":
            m = re.search(r"改成了?(" + "|".join(T.VALUES) + ")", body)
            vals = [m.group(1)] if m else []
        names = frozenset(n for n in T.NAMES if n in s)
        out.append(dict(d=d, k=k, lazy=lazy and k != "caught" and not (k == "letter" and vals),
                        v=vals[0] if vals else None, names=names))
    return sorted(out, key=lambda x: x["d"])


def f9_cands(X):
    """评审① c.py：末尾一串读时句之前最后一个字面装置句 = u（同人同装置的前一句视为诱饵时再往前），它前面同装置的字面句 = w。"""
    P = _devparse(X)
    i = len(P) - 1
    while i >= 0 and P[i]["lazy"]:
        i -= 1
    if i < 0:
        return None, None
    if i > 0 and P[i - 1]["k"] == P[i]["k"] and P[i - 1]["names"] == P[i]["names"] and not P[i - 1]["lazy"]:
        if any(x["k"] == P[i]["k"] and not x["lazy"] for x in P[:i - 1]):
            i -= 1
    u = P[i]["v"]
    ws = [x for x in P[:i] if x["k"] == P[i]["k"] and not x["lazy"]]
    return u, (ws[-1]["v"] if ws else None)


def f9_rules(X):
    import hashlib
    O = X["options"]
    u, w = f9_cands(X)
    u, w = u or O[0], w or O[0]
    coin = int(hashlib.sha256(X["story"].encode()).hexdigest(), 16) % 2
    return {"F9·候选u": u, "F9·候选w": w, "F9·候选二选一(随机)": (u, w)[coin]}


def f10_rule(X, Q):
    """评审① b.py：在结构（与文本反解等价的规格）上认出 α 块，逐对查 supports(α_k, σ_{k+1})；全支持答 u，否则答 w。"""
    import core as Cm
    sp = X["specs"]
    LIT = ("staged", "letter", "pretend", "intel", "misaddr", "caught")

    def same(a, b):
        return a["kind"] == b["kind"] and set(Cm.people_of(a)) == set(Cm.people_of(b))
    dev = [s for s in sp if s["kind"] in LIT]
    i = len(dev) - 1
    while i >= 0 and dev[i].get("v") is None:
        i -= 1
    if i > 0 and dev[i - 1].get("v") and same(dev[i], dev[i - 1]) and dev[i - 1]["v"] != dev[i]["v"] and i - 2 >= 0 \
            and any(d["kind"] == dev[i]["kind"] and d.get("v") for d in dev[:i - 1]):
        i -= 1
    a1 = dev[i]
    u = a1["v"]
    w = [d for d in dev[:i] if d["kind"] == a1["kind"] and d.get("v")][-1]["v"]
    chain = [a1] + [d for k, d in enumerate(dev[i + 1:]) if not same(d, dev[i + k])]
    paths = [c.get("sigma") for c in chain[1:]] + [Q]
    ok = all(Cm.supports(c, p) for c, p in zip(chain, paths))
    return u if ok else w


def all_rules2(X):
    P = tparse(X, norm=True)
    O = X["options"]
    out = all_rules(X)
    out["F6·追逐[同形相邻取较早]"] = chase_skiptwin(P["chrono"], P["chain"], len(P["chrono"])) or O[0]
    try:
        out.update(f9_rules(X))
    except Exception:
        out.update({"F9·候选u": O[0], "F9·候选w": O[0], "F9·候选二选一(随机)": O[0]})
    try:
        out["F10·局部查表×先验"] = f10_rule(X, P["chain"])
    except Exception:
        out["F10·局部查表×先验"] = O[0]
    return out
