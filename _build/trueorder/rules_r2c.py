"""评审 ① 第二轮 Claude 第三路（不计入收敛）原样收录。对抗评审 review1b：非递归捷径规则。
只用 replay.parse（扁平解析）+ 扁平真实状态 + 句序 + 选项；不调 simulate/gold，不维护任何嵌套世界图。"""
import replay

TO = {"leave": "H", "enter": "R", "peek": "HP", "unpeek": "H"}


def _flat(story):
    """扁平真实状态：states[i] = 第 i 事件发生前各人真实状态（R/H/HP）。"""
    cast, locs, ev = replay.parse(story)
    st = {p: "R" for p in cast}; out = []
    for e in ev:
        out.append(dict(st))
        if e["t"] == "act" and e["tid"] in TO:
            st[e["actor"]] = TO[e["tid"]]
    return ev, out


def _common(story, chain, opts=None, witness="all", moves_need_front=True):
    """「链上公认」单遍扫描：
    - cn 的进出门（全员可见）直接更新 cn 的公认状态；
    - cn 贴玻璃/离开玻璃只有在 c1..c(n-1)【真实地】都在走廊时才更新公认状态（witness=all），
      否则公认状态里 cn 仍是「走廊没看」；
    - 一次挪动计入，当且仅当公认状态下 cn 看得见屋里（或 cn 本人挪），且 c1..c(n-1) 真实都看得见；
    - 取最后一次计入的挪动（opts 给出时只计落点在选项里的）。"""
    ev, S = _flat(story)
    cn, front = chain[-1], chain[:-1]
    known, ans = "R", None
    for i, e in enumerate(ev):
        s = S[i]
        if e["t"] == "move":
            vis = known in ("R", "HP") or e["actor"] == cn
            if moves_need_front:
                vis = vis and all(s[c] in ("R", "HP") or e["actor"] == c for c in front)
            if vis and (opts is None or e["dest"] in opts):
                ans = e["dest"]
        elif e["actor"] == cn and e["tid"] in TO:
            if e["tid"] in ("leave", "enter"):
                known = TO[e["tid"]]
            else:
                inH = [s[c] in ("H", "HP") for c in front]
                ok = {"all": all(inH), "any": any(inH), "last": inH[-1]}[witness]
                if ok:
                    known = TO[e["tid"]]
    return ans


def _adj_pairs(ev, chain):
    cn, others = chain[-1], set(chain[:-1])
    isp = lambda e: e["t"] == "act" and e["tid"] == "peek" and e["actor"] == cn
    ise = lambda e: e["t"] == "act" and e["tid"] == "enter" and e["actor"] in others
    out = []
    for i in range(len(ev) - 1):
        if isp(ev[i]) and ise(ev[i + 1]): out.append((i, True))
        elif ise(ev[i]) and isp(ev[i + 1]): out.append((i, False))
    return out


def adj_peek_enter_first(story, chain, opts):
    """第一处「cn 贴玻璃 / 前链人推门回屋」相邻：贴在前→选较晚挪进的选项，进门在前→选较早的。"""
    ev = replay.parse(story)[2]; pr = _adj_pairs(ev, chain)
    last = lambda o: max([i for i, e in enumerate(ev) if e["t"] == "move" and e["dest"] == o] or [-1])
    a, b = sorted(opts, key=last)
    return (b if pr[0][1] else a) if pr else opts[0]


def _mk(opt_filter, **kw):
    def f(story, chain, opts):
        a = _common(story, chain, opts=opts if opt_filter else None, **kw)
        return a if a in opts else opts[0]
    return f


RULES = {
    "adj_peek_enter_first": adj_peek_enter_first,
    "common_any_witness": _mk(True, witness="any"),
    "common_last_witness": _mk(True, witness="last"),
    "common_all_nofrontmv": _mk(True, witness="all", moves_need_front=False),
    "common_all": _mk(False, witness="all"),
    "common_all_optfilter": _mk(True, witness="all"),
}
