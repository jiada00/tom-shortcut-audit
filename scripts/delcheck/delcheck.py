"""delcheck — 函数式 DEL 动作模型的最小核对器（narrdev 骨架例子用）。

模型（Baltag–Moss–Solecki 动作模型的「信念函数」特例）：
- 世界只有一个变量 X（多值），初值公共知识。
- 每个事件 = 若干动作点，每点带后置条件（X := v，或不改）；有一个实际点；
  每个点上每个人「以为发生的是哪个点」（单值边）。未写的边 = skip（以为什么都没发生）。
  skip 点不改 X，所有人从 skip 指向 skip。
- 证言按「信念覆写」处理：听者以为发生的点带 X := 所说之值（不做信念修正的细节）。
- 路径 (c1..cn) 的信念：对每个事件，从实际点出发依次沿 c1..cn 的边走到某点，按序施加后置条件。
- 支持事件 s_j = 前缀 j 上最后一个改写 X 的事件（2610.17777 的定义）；有效阶 r = |{s_1..s_n}|。

用法：uv run python _build/narrdev/delcheck.py  （跑文件末尾的全部例子）
"""
from __future__ import annotations


class Ev:
    def __init__(self, name, kind, points, actual, edges):
        self.name, self.kind = name, kind
        self.points = dict(points)
        self.points.setdefault("skip", {})
        self.actual = actual
        self.edges = edges  # {point: {agent: point}}

    def step(self, p, agent):
        if p == "skip":
            return "skip"
        return self.edges.get(p, {}).get(agent, "skip")


def belief(init, events, path):
    x, sup = init, "init"
    for e in events:
        p = e.actual
        for a in path:
            p = e.step(p, a)
        post = e.points[p]
        if "X" in post:
            x, sup = post["X"], e.name
    return x, sup


def check(title, init, events, chain, show=True):
    n = len(chain)
    pref = [belief(init, events, chain[:j]) for j in range(n + 1)]
    suff = [belief(init, events, chain[j:]) for j in range(1, n)]
    ans = pref[n][0]
    lower = [v for v, _ in pref[:n]] + [v for v, _ in suff]
    sups = [s for _, s in pref[1:]]
    r = len(set(sups))
    strong = ans not in lower
    prefix_ok = ans not in [v for v, _ in pref[:n]]
    if show:
        print(f"## {title}  问句链 = {'→'.join(chain)}")
        for j, (v, s) in enumerate(pref):
            lab = "现实" if j == 0 else "以为".join(chain[:j]) + "以为"
            print(f"  L{j} {lab:<24} {v:<6} 支持={s}")
        for j, (v, s) in enumerate(suff, 1):
            lab = "以为".join(chain[j:]) + "以为"
            print(f"  后缀 {lab:<22} {v:<6} 支持={s}")
        print(f"  有效阶 r={r}/{n}  答案≠现实与前缀={prefix_ok}  答案≠全部低阶(含后缀)={strong}\n")
    return dict(pref=pref, suff=suff, r=r, prefix_ok=prefix_ok, strong=strong)


# ---------- 事件构造器（每个对应一种 DEL 动作类型） ----------

def ont(name, group, v):
    """私下改动（ontic）：group 内互知，其余人以为没发生。group=全员即公开改动。"""
    return Ev(name, "ONT", {"a": {"X": v}}, "a", {"a": {g: "a" for g in group}})


def tell(name, group, v, eaves=None):
    """决定并宣布（改现实）：group 内互知。纯证言（不改现实）用 relay。
    eaves = 暗中偷听到这次决定的人（group 不知）。"""
    if eaves is None:
        return Ev(name, "ANN", {"a": {"X": v}}, "a", {"a": {g: "a" for g in group}})
    # a=实际（group→b：以为无人偷听）；O=偷听者所见（多名偷听者彼此知情）；b=group 以为的「无人偷听」版
    ev_ = [eaves] if isinstance(eaves, str) else list(eaves)
    return Ev(name, "ANN+EAV", {"a": {"X": v}, "O": {"X": v}, "b": {"X": v}}, "a",
              {"a": {**{g: "b" for g in group}, **{e: "O" for e in ev_}},
               "O": {**{e: "O" for e in ev_}, **{g: "b" for g in group}},
               "b": {g: "b" for g in group}})


def lie(name, speaker, hearers, v, partners=(), sources=(), seen_through=()):
    """撒谎：说者（及知情同伙 partners）知道是假的；听者以为说者真诚。
    实际点 L 不改 X；听者走到 h（X:=v，且以为说者也信 v）。"""
    E = {"L": {speaker: "L", **{p: "L" for p in partners}, **{h: "h" for h in hearers}},
         "h": {speaker: "h", **{h: "h" for h in hearers}, **{s_: "S" for s_ in sources}},
         "S": {**{s_: "S" for s_ in sources}, speaker: "S"}}   # 听者以为 sources 当初告诉了说者
    pts = {"L": {}, "h": {"X": v}, "S": {"X": v}}
    for t in seen_through:  # 识破的听者：自己不信；以为说者以为自己信了
        E["L"][t] = "T_" + t
        E["T_" + t] = {t: "T_" + t, speaker: "Lsp"}
        pts["T_" + t] = {}
    if seen_through:
        E["Lsp"] = {speaker: "Lsp", **{h: "h" for h in hearers}}
        pts["Lsp"] = {}
    return Ev(name, "LIE", pts, "L", E)


def staged(name, speaker, partner, eaves, v, partner_in_on=True, tipster=None):
    """设计偷听：说者知道 eaves 在偷听，故意对 partner 说假话 v。
    eaves 以为说者与 partner 是真诚私谈、且不知自己在听。
    partner_in_on：partner 是否知道这是演给 eaves 听的。tipster：通风报信者（知情，不在场）。"""
    insiders = [speaker] + ([partner] if partner_in_on else []) + ([tipster] if tipster else [])
    E = {"S": {**{i: "S" for i in insiders}, eaves: "O"},
         # O：eaves 以为的——真诚私谈，被我偷听到；说者/partner 以为没人听
         "O": {eaves: "O", speaker: "P", partner: "P"},
         # P：说者真诚私下对 partner 说 v（无人偷听）
         "P": {speaker: "P", partner: "P"}}
    if not partner_in_on:
        E["S"][partner] = "P"  # partner 以为是真诚私谈
    return Ev(name, "STAGED", {"S": {}, "O": {"X": v}, "P": {"X": v}}, "S", E)


def eaves_secret(name, speaker, hearers, eaves, v):
    """偶然偷听：说者真诚对 hearers 说 v；说者与听者不知 eaves 在听。证言不改现实。"""
    grp = [speaker, *hearers]
    E = {"A": {**{h: "H" for h in grp}, eaves: "O"},
         "H": {h: "H" for h in grp},
         "O": {eaves: "O", **{h: "H" for h in grp}}}
    return Ev(name, "EAV", {"A": {}, "H": {"X": v}, "O": {"X": v}}, "A", E)


def report(name, speaker, hearers, about, v):
    """转告他人的信念：说者私下告诉 hearers「about 以为 X 是 v」。about 可为一人或一条链 [p1,p2,..]
    （「p1 以为 p2 以为 … 是 v」）。听者自己的 X 信念不变；只改链末那一层。
    about==speaker 时 = 听者得知「说者自己以为 v」。"""
    chain = [about] if isinstance(about, str) else list(about)
    grp = [speaker, *hearers]
    E = {"A": {g: "R" for g in grp}, "R": {g: "R" for g in grp}}  # A=实际点：about 本人不在场
    pts = {"A": {}, "R": {}}
    cur = "R"
    for i, p in enumerate(chain):
        nxt = f"K{i}"
        E[cur][p] = nxt
        E.setdefault(nxt, {})[p] = nxt
        pts[nxt] = {"X": v} if i == len(chain) - 1 else {}
        cur = nxt
    return Ev(name, "REPORT", pts, "A", E)


def letter(name, writer, reader, courier, orig, fake=None, peeker=None, accomplices=()):
    """书信：writer 写 orig 给 reader，courier 送。fake 不为 None = courier 拆信换成 fake（私下动作，
    writer/reader 都以为信原样送达；accomplices = 知情同伙）。peeker = 第三人暗中拆看后重封。
    证言不改现实。writer 以为 reader 读到 orig；reader 以为 writer 写的就是所读内容。"""
    got = orig if fake is None else fake
    pts = {"A": {}, "W": {"X": orig}, "F": {"X": got}}
    E = {"W": {writer: "W", reader: "W"},
         "F": {writer: "F", reader: "F"},
         "A": {writer: "W", reader: "F"}}
    if fake is not None:
        pts["C"] = {"X": orig}
        E["C"] = {courier: "C", writer: "W", reader: "F", **{a: "C" for a in accomplices}}
        E["A"][courier] = "C"
        for a in accomplices:
            E["A"][a] = "C"
    if peeker:
        pts["K"] = {"X": got}
        E["A"][peeker] = "K"
        E["K"] = {peeker: "K", writer: "W", reader: "F"}
    return Ev(name, "LETTER" + ("-SWAP" if fake else ""), pts, "A", E)


def custom(name, kind, points, actual, edges):
    return Ev(name, kind, points, actual, edges)


if __name__ == "__main__":
    import examples  # noqa: F401  （同目录 examples.py 里登记全部骨架例子）


def relay(name, speaker, hearers, v, sources=(), speaker_view=None):
    """转述：说者私下对 hearers 说「（sources 说）X 是 v」。证言不改现实。
    听者以为说者信 v，并以为 sources 也信 v（S 点：sources 当初只告诉了说者，不知听者如今得知）。
    speaker_view：说者以为自己说出口的值（None=真诚转述；不同=口误，说者本人信念不变）。"""
    grp = [speaker, *hearers]
    # SP：说者自己的视角——自己的信念不因说出口而「被支持」，只更新「听者以为」
    pts = {"R": {}, "SP": {}, "H": {"X": v}, "S": {"X": v}}
    E = {"H": {**{g: "H" for g in grp}, **{s_: "S" for s_ in sources}},
         "S": {**{s_: "S" for s_ in sources}, speaker: "S"},
         "SP": {speaker: "SP", **{h: "H" for h in hearers}},
         "R": {speaker: "SP", **{h: "H" for h in hearers}}}
    if speaker_view is not None and speaker_view != v:
        pts["SV"] = {"X": speaker_view}
        E["R"][speaker] = "SV"
        E["SV"] = {g: "SV" for g in grp}
    return Ev(name, "RELAY", pts, "R", E)


def scan(init, events, agents, n):
    """枚举 n 阶问句链（相邻不重复），列出 r=n 且答案≠全部低阶 的链。"""
    import itertools
    out = []
    for ch in itertools.product(agents, repeat=n):
        if any(ch[i] == ch[i + 1] for i in range(n - 1)):
            continue
        res = check("", init, events, list(ch), show=False)
        if res["r"] == n and res["prefix_ok"]:
            out.append(("→".join(ch), res["pref"][n][0], "强" if res["strong"] else "前缀"))
    return out


def overheard(ev, eaves):
    """给任一事件加「知情的暗中旁听者」eaves（str 或 list）：他看到的就是实际点（知道谁在撒谎、谁在演），
    其他人（当事人、此前已有的旁听者）都不知道他在。

    delfix 修（P0-1）：原写法在实际点上直接给旁听者加自环，而当事人在实际点上也自环（指回实际点），
    于是「当事人以为旁听者知情」，旁听者也对同句的其他目击者不隐身——违反「暗中」与前言第 4 条。
    现在每次调用把实际点拆出一层新点（名字加 "+"，成为新的 actual）：
      · 新点复制上一个实际点的后置条件与全部边：当事人、旧旁听者沿边走仍落回旧点（看不到新旁听者）；
      · 新旁听者只在新点上自指；同一次调用传入的名单彼此知道对方在场（互知）。
    要「互知」就一次传 list；分次调用 = 彼此不知对方在场（对应「摸底句补的暗中目击者」）。
    ev.eav 记录已加入的旁听者（供 reveal 去重）。"""
    ws = [eaves] if isinstance(eaves, str) else list(eaves)
    if not ws:
        return ev
    new = ev.actual + "+"
    ev.points[new] = dict(ev.points[ev.actual])
    ev.edges[new] = dict(ev.edges.get(ev.actual, {}))
    ev.actual = new
    for w in ws:
        ev.edges[new][w] = new
    ev.kind += "+EAV"
    ev.eav = list(getattr(ev, "eav", [])) + ws
    for w in ws:
        if f"({w}暗中听见)" not in ev.name:
            ev.name += f"({w}暗中听见)"
    return ev


def misaddressed(name, speaker, intended, hearer, v):
    """错认受话人：说者以为在对 intended 说 v（真诚），实际听到的是 hearer；
    hearer 知道说者认错了人（以为是对 intended 说的）；intended 什么都不知道。证言不改现实。"""
    pts = {"A": {}, "SP": {"X": v}, "T": {"X": v}, "M": {"X": v}}
    E = {"A": {speaker: "SP", hearer: "M"},
         "SP": {speaker: "SP", intended: "T"},      # 说者以为：intended 听到了
         "T": {speaker: "T", intended: "T"},
         "M": {hearer: "M", speaker: "SP"}}         # hearer 所见：说者以为自己在对 intended 说
    return Ev(name, "MISADDR", pts, "A", E)


def pair(title, init, A, B, chain):
    """成对改法核对：A/B 两版问同一链。要求两版都 r=n 且满足强判据、顶层答案不同；
    报告低阶（现实与前缀）是否不变——不变说明翻转只来自顶层那一个改动。"""
    ra = check(title + " ·A版", init, A, chain, show=False)
    rb = check(title + " ·B版", init, B, chain, show=False)
    n = len(chain)
    lowA = [v for v, _ in ra["pref"][:n]]
    lowB = [v for v, _ in rb["pref"][:n]]
    ok = (ra["r"] == rb["r"] == n and ra["strong"] and rb["strong"]
          and ra["pref"][n][0] != rb["pref"][n][0])
    print(f"## 成对 {title}: A答={ra['pref'][n][0]} B答={rb['pref'][n][0]}  "
          f"rA={ra['r']} rB={rb['r']} 强A={ra['strong']} 强B={rb['strong']}  "
          f"低阶不变={lowA == lowB}  {'✓' if ok else '✗'}")
    PAIR_SC[title] = shortcut_report(title, init, [("A", A), ("B", B)], chain)
    print()
    return ok


PAIR_SC = {}


# ---------- 浅层捷径基线（评审②提出的规则，机械实现；按事件名文本 + 事件里出现的值） ----------
TRICK = ("演", "换", "骗", "装", "错当", "假", "故意")


def _vals(e):
    vs = []
    for p in e.points.values():
        if "X" in p and p["X"] not in vs:
            vs.append(p["X"])
    return vs


def _val(e):
    vs = _vals(e)
    return vs[0] if vs else None


def shortcuts(init, events, chain):
    """返回 {规则名: 规则给出的答案}。值取事件里出现的第一个值（换信事件取原信值）。"""
    vevs = [e for e in events if _val(e) is not None]
    pub = _val(events[0]) if events and events[0].kind == "ANN" and len(events[0].edges.get(events[0].actual, {})) >= 4 else init
    out = {}
    cnt = lambda e: sum(1 for c in set(chain) if c in e.name)
    full = [e for e in vevs if cnt(e) == len(set(chain))]
    out["G1全链同句取最晚"] = _val(full[-1]) if full else None
    best = max((cnt(e) for e in vevs), default=0)
    out["G1'点名最多取最晚"] = _val([e for e in vevs if cnt(e) == best][-1]) if vevs else None
    tr = [e for e in vevs if any(t in e.name for t in TRICK)]
    out["G2首个诡计词句"] = _val(tr[0]) if tr else None
    out["末个诡计词句"] = _val(tr[-1]) if tr else None
    priv = [v for e in vevs for v in _vals(e) if v not in (init, pub)]
    out["R14最早非公开值"] = priv[0] if priv else None
    out["最晚值"] = _val(vevs[-1]) if vevs else None
    out["R4第一事件值"] = _val(vevs[0]) if vevs else None
    from collections import Counter
    c = Counter(v for e in vevs for v in _vals(e))
    out["R11最常见值"] = c.most_common(1)[0][0] if c else None
    nest = [e for e in vevs if "以为" in e.name]
    out["R7字面嵌套句取最晚"] = _val(nest[-1]) if nest else None
    return out


def shortcut_report(title, init, variants, chain):
    """variants = [(标签, events)]；成对时传 A、B 两版。规则在全部版本上都答对才算「中」。"""
    n = len(chain)
    golds = [belief(init, ev, chain)[0] for _, ev in variants]
    rules = None
    hits = {}
    for (lab, ev), g in zip(variants, golds):
        sc = shortcuts(init, ev, chain)
        for k, v in sc.items():
            hits.setdefault(k, []).append(v == g)
    bad = [k for k, h in hits.items() if all(h)]
    print(f"## 捷径 {title} 金={golds}  全中的规则={bad or '无'}")
    return bad
