"""narrgen2（exp015 v2）用的 delcheck 扩展构造器。只新增文件，不改 delcheck.py / narrgen_ext.py 的判定逻辑。

新增：
- reveal(name, learner, base, witnesses=())
    摸底：learner 事后得知 base 事件的实情（可带若干「当时暗中目击」的人）。
    点结构 = base 的整份拷贝（点名加前缀 b:），新实际点 A 上只有 learner 一条边，指向 base 实际点的拷贝；
    每个 witness 在拷贝的实际点上自指（= 他当时看到的就是实情，旁人不知他在）。其余人以为什么都没发生。
    于是沿 learner → (witness →) 后续链 走，等于「learner 以为：(witness 以为：) 按 base 的实情往下推」。
    base 的后置条件在 learner 的视角里于本事件时刻重放，所以本事件是该路径上的支持事件。
- smear2(name, speaker, hearers, about, v, witnesses=())
    离间（v2，修 v1 账本 P1）：说者编话转告「about 链的行为」，自己不信（同 lie 的点结构）；
    听者以为说者真诚，彼此互知；witnesses 知情暗中旁听（看到实际点）。about 可 1–2 人。
"""
from __future__ import annotations
from delcheck import Ev


def _ls(x):
    if x is None:
        return []
    return [x] if isinstance(x, str) else list(x)


def reveal(name, learner, base, witnesses=()):
    from delcheck import overheard
    ws = _ls(witnesses)
    pre = lambda p: p if p == "skip" else "b:" + p  # noqa: E731
    pts = {}
    for p, post in base.points.items():
        if p != "skip":
            pts[pre(p)] = dict(post)
    E = {pre(p): {a: pre(q) for a, q in row.items()} for p, row in base.edges.items()}
    E.setdefault(pre(base.actual), {})
    # delfix（P0-1）：目击者进拷贝的实际点要走 overheard 拆点（当事人仍指向不含目击者的原点），
    # 不能直接在实际点上自环（否则当事人沿边走会「知道」目击者在场）
    inner = Ev("", "", pts, pre(base.actual), E)
    # base 里已经加过的目击者（base.eav，通常 = obs 回写）不重复加
    inner = overheard(inner, [w for w in ws if w not in getattr(base, "eav", [])])
    pts2 = {"A": {}, **{p: q for p, q in inner.points.items() if p != "skip"}}
    E2 = {"A": {learner: inner.actual}, **inner.edges}
    return Ev(name, "REVEAL", pts2, "A", E2)


def smear2(name, speaker, hearers, about, v, witnesses=()):
    hs, chain, ws = _ls(hearers), _ls(about), _ls(witnesses)
    pts = {"L": {}, "R": {}}
    E = {"L": {speaker: "L", **{h: "R" for h in hs}},
         "R": {speaker: "R", **{h: "R" for h in hs}}}
    cur = "R"
    for i, p in enumerate(chain):
        nxt = f"K{i}"
        E[cur][p] = nxt
        E.setdefault(nxt, {})[p] = nxt
        pts[nxt] = {"X": v} if i == len(chain) - 1 else {}
        cur = nxt
    from delcheck import overheard
    # delfix（P0-1）：旁听者走 overheard 拆点，说者不知道他在
    ev = overheard(Ev(name, "SMEAR2", pts, "L", E), ws)
    ev.name = name  # 保持与旧版同名（支持事件按名字计）
    return ev


def relay2(name, speaker, hearers, v, sources=(), witnesses=()):
    """S9 死间的后句：说者真诚转述（说者本人信 v，听者以为说者与 sources 都信 v），可带暗中旁听者。"""
    from delcheck import relay, overheard
    ev = relay(name, speaker, _ls(hearers), v, sources=_ls(sources))
    return overheard(ev, _ls(witnesses))   # 一次传名单：同句旁听者互知（delfix）


def discover(name, finders, about, v, watchers=()):
    """S10 栽赃的发现句：finders 一起（互知）搜出证物，由此推出「about 链的打算是 v」（行为显露，同 report，
    但没有说者）；watchers 暗中看着（看到实际点），finders 不知。about 可 1–2 人。"""
    fs, chain, ws = _ls(finders), _ls(about), _ls(watchers)
    pts = {"A": {}, "R": {}}
    E = {"A": {**{f: "R" for f in fs}, **{w: "A" for w in ws}}, "R": {f: "R" for f in fs}}
    cur = "R"
    for i, p in enumerate(chain):
        nxt = f"K{i}"
        E[cur][p] = nxt
        E.setdefault(nxt, {})[p] = nxt
        pts[nxt] = {"X": v} if i == len(chain) - 1 else {}
        cur = nxt
    return Ev(name, "DISCOVER", pts, "A", E)


def late_letter(name, writer, reader, v, witnesses=()):
    """S11 时间差消息的送到句：reader 读到信（信 v，并以为写信人信 v）；写信人知道信会送到（以为 reader 读到 v），
    但自己的看法不因信送到而变（WS 点不改 X）；witnesses 暗中看着 reader 拆信（互知彼此在场，WT 点）：
    他们也读到了信上的话，以为 reader 和写信人都信 v，reader 不知他们在。"""
    ws = _ls(witnesses)
    pts = {"A": {}, "F": {"X": v}, "WS": {}, "WT": {"X": v}}
    E = {"A": {reader: "F", writer: "WS", **{w: "WT" for w in ws}},
         "F": {reader: "F", writer: "F"},
         "WS": {writer: "WS", reader: "F"},
         "WT": {**{w: "WT" for w in ws}, reader: "F", writer: "F"}}
    return Ev(name, "LATELETTER", pts, "A", E)


def write(name, writer, reader, v):
    """S11 写信句：写信人写下 v（当时自己信 v：私下的 ont），信还在路上，收信人不知。"""
    from delcheck import ont
    return ont(name, [writer], v)


def noop(name, **_):
    """只承载文本（如 S10 布置证物、S11 写信）的句子：不改任何人的看法。"""
    return Ev(name, "NOOP", {"a": {}}, "a", {"a": {}})


def build2(spec, built=None):
    """spec = {"ctor", "kw", "ref"(可选：被引用句的序号), "obs"(可选：实际事件上的暗中旁听者)} → Ev。
    reveal 的 base 取 built[ref]（已建好的被引用事件，含其 obs）。"""
    import narrgen_ext as NX
    from delcheck import overheard
    c, kw = spec["ctor"], dict(spec["kw"])
    if c == "reveal":
        kw.pop("v", None)
        ev = reveal(kw.pop("name", ""), base=built[spec["ref"]], **kw)
    elif c in CTORS2:
        ev = CTORS2[c](**kw)
    else:
        ev = NX.build({"ctor": c, "kw": kw})
    for w in _ls(spec.get("obs")):   # obs（摸底句补的暗中目击者）逐个独立一层：互不知对方在场，也不被 D 的原有目击者知道
        ev = overheard(ev, w)
    return ev


CTORS2 = dict(smear2=smear2, relay2=relay2, discover=discover, late_letter=late_letter, noop=noop, write=write)
