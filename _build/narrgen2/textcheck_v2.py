"""exp015 v2 · 文本→事件核（独立于生成器构造器）。

只读题面文字（前言之后的人物行、逐句正文、问句），不看 item 里的 specs：
1. 用模板库（behavior_templates_v2，只取渲染函数）以哨兵渲染每种句式的全部措辞变体，转成正则；
   名单位置收 1+ 个名字（顺序不论），可选段渲染「有 / 无」两版，about 渲染 1 人 / 2 人两版。
2. 每句解析出句式 + 角色 + 值 + 所引日子；同一句有两种语义不同的解析 → 判「解析不唯一」作废。
3. 用本文件自写的事件构造器（只 import delcheck 的 Ev / check，不 import gen_v2 / narrgen_ext / narrgen2_ext）
   按日子排序重建事件；跨句引用（第 d 日）从被引句取值 / 角色；摸底句的暗中目击者回写到被引句的实际点。
4. 按问句链重算金标与有效阶，与 item 记录的 gold / r 比；不一致即作废（计入 G-a）。
"""
from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts" / "delcheck"))
sys.path.insert(0, str(HERE))
from delcheck import Ev, check  # noqa: E402
import behavior_templates_v2 as BT  # noqa: E402  （只用 T / DOMAINS / 人名表做正则）

INIT = "（无）"
ALLNAMES = sorted(BT.TIANGAN + BT.CNAMES, key=len, reverse=True)
NAME_RE = "(?:" + "|".join(map(re.escape, ALLNAMES)) + ")"
LIST_RE = NAME_RE + "(?:、" + NAME_RE + ")*"

# 句式 → 角色表：n 单名 · L 名单 · O 可选名单 · v/orig/fake 值 · ab 行为链（1–2 人）· rd 所引日子
SCHEMA = {
    "tell_public": dict(v="v"), "ont": dict(group="L", v="v"),
    "relay": dict(speaker="n", hearers="L", v="v"), "report": dict(speaker="n", hearers="L", about="ab", v="v"),
    "eaves_secret": dict(speaker="n", hearers="L", eaves="n", v="v"),
    "group_report": dict(speaker="n", hearers="L", about="ab", v="v"),
    "sep_report": dict(speaker="n", hearers="L", about="ab", v="v"),
    "gossip": dict(speaker="n", hearers="L", named="L", about="ab1", v="v"),
    "staged2": dict(speaker="n", partners="L", eaves="n", tipsters="O", v="v"),
    "letter2": dict(writer="n", reader="n", courier="n", accomplices="O", orig="v", fake="v"),
    "pretend": dict(speaker="n", hearers="L", witnesses="O", v="v"),
    "smear2": dict(speaker="n", hearers="L", about="ab", witnesses="O", v="v"),
    "intel": dict(speaker="n", hearers="L", eaves="L", v="v"),
    "misaddr2": dict(speaker="n", intended="n", hearer="n", witnesses="O", v="v"),
    "caught": dict(catcher="n", owner="n", eaves="O", v="v"),
    "bluff": dict(speaker="n", hearers="L", v="v"),
    "reveal": dict(learner="n", witnesses="O", rd="rd"),
    "lie9": dict(speaker="n", hearers="L", partners="O", v="v"),
    "relay2": dict(speaker="n", hearers="L", witnesses="O", rd="rd"),
    "plant": dict(planter="n", about="ab", v="v"),
    "discover": dict(finders="L", watchers="O", rd="rd"),
    "write": dict(writer="n", reader="n", v="v"),
    "late_letter": dict(witnesses="O", rd="rd"),
    "lie12": dict(speaker="n", hearers="L", v="v"),
    "pretend12": dict(speaker="n", hearers="L", witnesses="O", rd="rd"),
    "group_ref": dict(speaker="n", hearers="L", about="L", x="n", y="L", rd="rd"),
    "sep_ref": dict(speaker="n", hearers="L", about="L", x="n", y="L", rd="rd"),
}
SENT = "⟦{}⟧"


def _variants(schema):
    """展开可选段与行为链长度。返回 [(kw_sentinel, roles)]，roles: 哨兵键 → (字段, 类型)。"""
    out = [({}, {})]
    for k, ty in schema.items():
        nxt = []
        for kw, roles in out:
            if ty in ("n", "rd"):
                opts = [(SENT.format(k), {k: (k, ty)})]
            elif ty in ("L",):
                opts = [([SENT.format(k)], {k: (k, "L")})]
            elif ty == "O":
                opts = [([SENT.format(k)], {k: (k, "L")}), ([], {})]
            elif ty == "v":
                opts = [(SENT.format(k), {k: (k, "v")})]
            elif ty in ("ab", "ab1"):
                opts = [([SENT.format(k)], {k: (k, "ab0")})]
                if ty == "ab":
                    opts.append(([SENT.format(k), SENT.format(k + "2")], {k: (k, "ab0"), k + "2": (k, "ab1")}))
            for val, r in opts:
                nxt.append((dict(kw, **{k: val}), dict(roles, **r)))
        out = nxt
    return out


def _lit(s):
    parts = re.split("⟦[a-z0-9_]+⟧", s)
    return max(parts, key=len)


@lru_cache(maxsize=None)
def patterns(dom):
    """dom → [(tpl, compiled, roles, literal)]。"""
    D = BT.DOMAINS[dom]
    vals = sorted(D["pool"], key=len, reverse=True)
    VAL_RE = "(?:" + "|".join(map(re.escape, vals)) + ")"
    seen, out = set(), []
    for tpl, fs in BT.T.items():
        for kw, roles in _variants(SCHEMA[tpl]):
            for i, f in enumerate(fs):
                for t in range(12):
                    try:
                        s = f(dict(kw), D, t)
                    except (KeyError, IndexError, ValueError, TypeError):
                        continue
                    if (tpl, s) in seen:
                        continue
                    seen.add((tpl, s))
                    rx = re.escape(s)
                    done = set()

                    def sub(m):
                        key = m.group(1)
                        g = "g_" + key
                        if key in done:
                            return f"(?P={g})"
                        done.add(key)
                        ty = roles[key][1]
                        body = {"n": NAME_RE, "L": LIST_RE, "ab0": NAME_RE, "ab1": NAME_RE, "v": VAL_RE, "rd": r"\d+"}[ty]
                        return f"(?P<{g}>{body})"
                    rx = re.sub(r"⟦([a-z0-9_]+)⟧", sub, rx)
                    used = {k: v for k, v in roles.items() if k in done}
                    out.append((tpl, re.compile(rx), used, _lit(s)))
    return out


def parse_sentence(body, dom, people):
    """→ 解析集合（去重后的语义签名）。"""
    res = {}
    for tpl, rx, roles, lit in patterns(dom):
        if lit and lit not in body:
            continue
        m = rx.fullmatch(body)
        if not m:
            continue
        kw = {}
        for key, (field, ty) in roles.items():
            x = m.group("g_" + key)
            if ty == "L":
                kw[field] = tuple(sorted(x.split("、")))
            elif ty in ("ab0", "ab1"):
                kw.setdefault("_ab", {})[ty] = x
            elif ty == "rd":
                kw[field] = int(x)
            else:
                kw[field] = x
        ab = kw.pop("_ab", None)
        if ab is not None:
            kw["about"] = (ab["ab0"],) + ((ab["ab1"],) if "ab1" in ab else ())
        names = [y for k, x in kw.items() if k not in ("v", "orig", "fake", "rd", "named")
                 for y in ([x] if isinstance(x, str) else x)]
        if any(y not in people for y in names):
            continue
        sig = (SEM.get(tpl, tpl), tuple(sorted((k, v) for k, v in kw.items() if k != "named")))
        res[sig] = (tpl, kw)
    return list(res.values())


# 渲染名 → 语义名（同一语义的不同句式合并，避免「解析不唯一」误报）
SEM = {"group_report": "report", "gossip": "report", "pretend12": "pretend12", "bluff": "bluff"}


# ───────────────────────── 自写事件构造器（只用 Ev） ─────────────────────────
def _ov(ev, ws):
    """暗中旁听者（delfix P0-1 修；与 delcheck.overheard 同语义，但本文件独立实现）：
    每次调用把实际点拆出一层新点（名字加 +，成新 actual），复制旧点的后置条件与全部边；
    当事人 / 旧旁听者沿边仍落回旧点（不知新旁听者在）；同一次调用的名单互知。"""
    ws = list(ws)
    if not ws:
        return ev
    new = ev.actual + "+"
    ev.points[new] = dict(ev.points[ev.actual])
    ev.edges[new] = dict(ev.edges.get(ev.actual, {}))
    ev.actual = new
    for w in ws:
        ev.edges[new][w] = new
    ev.eav = list(getattr(ev, "eav", [])) + ws
    return ev


def e_ont(group, v):
    return Ev("", "ONT", {"a": {"X": v}}, "a", {"a": {g: "a" for g in group}})


def e_tell(group, v, eaves=()):
    if not eaves:
        return e_ont(group, v)
    return Ev("", "ANN+EAV", {"a": {"X": v}, "O": {"X": v}, "b": {"X": v}}, "a",
              {"a": {**{g: "b" for g in group}, **{e: "O" for e in eaves}},
               "O": {**{e: "O" for e in eaves}, **{g: "b" for g in group}},
               "b": {g: "b" for g in group}})


def e_relay(speaker, hearers, v):
    grp = [speaker, *hearers]
    return Ev("", "RELAY", {"R": {}, "SP": {}, "H": {"X": v}}, "R",
              {"H": {g: "H" for g in grp}, "SP": {speaker: "SP", **{h: "H" for h in hearers}},
               "R": {speaker: "SP", **{h: "H" for h in hearers}}})


def _chain(pts, E, cur, about, v):
    for i, p in enumerate(about):
        nxt = f"K{i}"
        E[cur][p] = nxt
        E.setdefault(nxt, {})[p] = nxt
        pts[nxt] = {"X": v} if i == len(about) - 1 else {}
        cur = nxt


def e_report(speaker, hearers, about, v):
    grp = [speaker, *hearers]
    pts, E = {"A": {}, "R": {}}, {"A": {g: "R" for g in grp}, "R": {g: "R" for g in grp}}
    _chain(pts, E, "R", list(about), v)
    return Ev("", "REPORT", pts, "A", E)


def e_sep(speaker, hearers, about, v):
    about = list(about)
    pts, E = {"A": {}, "RS": {}}, {"A": {speaker: "RS", **{h: f"R_{h}" for h in hearers}}, "RS": {speaker: "RS", about[0]: "K0"}}
    for h in hearers:
        pts[f"R_{h}"] = {}
        E[f"R_{h}"] = {h: f"R_{h}", about[0]: "K0"}
    for i, p in enumerate(about):
        pts[f"K{i}"] = {"X": v} if i == len(about) - 1 else {}
        E.setdefault(f"K{i}", {})[p] = f"K{i}"
        if i + 1 < len(about):
            E[f"K{i}"][about[i + 1]] = f"K{i + 1}"
    return Ev("", "SEP", pts, "A", E)


def e_lie(speaker, hearers, v, partners=(), seen=()):
    E = {"L": {speaker: "L", **{p: "L" for p in partners}, **{h: "h" for h in hearers}},
         "h": {speaker: "h", **{h: "h" for h in hearers}}}
    pts = {"L": {}, "h": {"X": v}}
    for t in seen:
        E["L"][t] = "T_" + t
        E["T_" + t] = {t: "T_" + t, speaker: "Lsp"}
        pts["T_" + t] = {}
    if seen:
        E["Lsp"] = {speaker: "Lsp", **{h: "h" for h in hearers}}
        pts["Lsp"] = {}
    return Ev("", "LIE", pts, "L", E)


def e_staged(speaker, partners, eaves, v, tipsters=()):
    ins = [speaker, *partners, *tipsters]
    E = {"S": {**{i: "S" for i in ins}, eaves: "O"}, "O": {eaves: "O", speaker: "P", **{p: "P" for p in partners}},
         "P": {speaker: "P", **{p: "P" for p in partners}}}
    return Ev("", "STAGED", {"S": {}, "O": {"X": v}, "P": {"X": v}}, "S", E)


def e_letter(writer, reader, courier, orig, fake, acc=()):
    pts = {"A": {}, "W": {"X": orig}, "F": {"X": fake}, "C": {"X": orig}}
    E = {"W": {writer: "W", reader: "W"}, "F": {writer: "F", reader: "F"},
         "A": {writer: "W", reader: "F", courier: "C", **{a: "C" for a in acc}},
         "C": {courier: "C", writer: "W", reader: "F", **{a: "C" for a in acc}}}
    return Ev("", "LETTER", pts, "A", E)


def e_smear(speaker, hearers, about, v, ws=()):
    pts, E = {"L": {}, "R": {}}, {"L": {speaker: "L", **{h: "R" for h in hearers}},
                                  "R": {speaker: "R", **{h: "R" for h in hearers}}}
    _chain(pts, E, "R", list(about), v)
    return _ov(Ev("", "SMEAR", pts, "L", E), ws)


def e_eav(speaker, hearers, eaves, v):
    grp = [speaker, *hearers]
    E = {"A": {**{h: "H" for h in grp}, **{e: "O" for e in eaves}}, "H": {h: "H" for h in grp},
         "O": {**{e: "O" for e in eaves}, **{h: "H" for h in grp}}}
    return Ev("", "EAV", {"A": {}, "H": {"X": v}, "O": {"X": v}}, "A", E)


def e_misaddr(speaker, intended, hearer, v):
    return Ev("", "MIS", {"A": {}, "SP": {"X": v}, "T": {"X": v}, "M": {"X": v}}, "A",
              {"A": {speaker: "SP", hearer: "M"}, "SP": {speaker: "SP", intended: "T"},
               "T": {speaker: "T", intended: "T"}, "M": {hearer: "M", speaker: "SP"}})


def e_reveal(learner, base, ws=()):
    pre = lambda p: p if p == "skip" else "b:" + p  # noqa: E731
    pts = {"A": {}, **{pre(p): dict(q) for p, q in base.points.items() if p != "skip"}}
    E = {"A": {learner: pre(base.actual)}, **{pre(p): {a: pre(q) for a, q in row.items()} for p, row in base.edges.items()}}
    E.setdefault(pre(base.actual), {})
    inner = _ov(Ev("", "", {p: q for p, q in pts.items() if p != "A"}, pre(base.actual), E),
                [w for w in ws if w not in getattr(base, "eav", [])])
    pts = {"A": {}, **{p: q for p, q in inner.points.items() if p != "skip"}}
    E = {"A": {learner: inner.actual}, **inner.edges}
    return Ev("", "REVEAL", pts, "A", E)


def e_discover(finders, about, v, watchers=()):
    pts, E = {"A": {}, "R": {}}, {"A": {**{f: "R" for f in finders}, **{w: "A" for w in watchers}}, "R": {f: "R" for f in finders}}
    _chain(pts, E, "R", list(about), v)
    return Ev("", "DISC", pts, "A", E)


def e_late(writer, reader, v, ws=()):
    return Ev("", "LATE", {"A": {}, "F": {"X": v}, "WS": {}, "WT": {"X": v}}, "A",
              {"A": {reader: "F", writer: "WS", **{w: "WT" for w in ws}}, "F": {reader: "F", writer: "F"},
               "WS": {writer: "WS", reader: "F"}, "WT": {**{w: "WT" for w in ws}, reader: "F", writer: "F"}})


def e_noop():
    return Ev("", "NOOP", {"a": {}}, "a", {"a": {}})


class Bad(Exception):
    pass


def build_all(parsed, people):
    """parsed: [(day, tpl, kw)]（已按日子排序）→ [Ev]。"""
    byday = {d: (tpl, kw) for d, tpl, kw in parsed}
    obs = {}
    for d, tpl, kw in parsed:
        if tpl == "reveal":
            if kw["rd"] not in byday:
                raise Bad(f"第{d}日引用的第{kw['rd']}日不存在")
            obs.setdefault(kw["rd"], []).extend(kw.get("witnesses", ()))
    built = {}

    def ref(kw, d, want):
        r = kw["rd"]
        if r not in byday or r >= d:
            raise Bad(f"第{d}日引用第{r}日无效")
        if byday[r][0] not in want:
            raise Bad(f"第{d}日引用的第{r}日是 {byday[r][0]}，应为 {want}")
        return byday[r][1]

    evs = []
    for d, tpl, kw in parsed:
        g = lambda k: list(kw.get(k, ()))  # noqa: E731
        if tpl == "tell_public":
            e = e_ont(people, kw["v"])
        elif tpl == "ont":
            e = e_ont(g("group"), kw["v"])
        elif tpl == "relay":
            e = e_relay(kw["speaker"], g("hearers"), kw["v"])
        elif tpl in ("report", "group_report", "gossip"):
            e = e_report(kw["speaker"], g("hearers"), g("about"), kw["v"])
        elif tpl == "sep_report":
            e = e_sep(kw["speaker"], g("hearers"), g("about"), kw["v"])
        elif tpl == "eaves_secret":
            e = e_eav(kw["speaker"], g("hearers"), [kw["eaves"]], kw["v"])
        elif tpl == "staged2":
            e = e_staged(kw["speaker"], g("partners"), kw["eaves"], kw["v"], g("tipsters"))
        elif tpl == "letter2":
            e = e_letter(kw["writer"], kw["reader"], kw["courier"], kw["orig"], kw["fake"], g("accomplices"))
        elif tpl in ("pretend", "bluff"):
            e = _ov(e_report(kw["speaker"], g("hearers"), [kw["speaker"]], kw["v"]), g("witnesses"))
        elif tpl == "smear2":
            e = e_smear(kw["speaker"], g("hearers"), g("about"), kw["v"], g("witnesses"))
        elif tpl == "intel":
            e = e_eav(kw["speaker"], g("hearers"), g("eaves"), kw["v"])
        elif tpl == "misaddr2":
            e = _ov(e_misaddr(kw["speaker"], kw["intended"], kw["hearer"], kw["v"]), g("witnesses"))
        elif tpl == "caught":
            e = e_tell([kw["owner"], kw["catcher"]], kw["v"], g("eaves"))
        elif tpl == "lie9":
            e = e_lie(kw["speaker"], g("hearers"), kw["v"], partners=g("partners"))
        elif tpl == "lie12":
            e = e_lie(kw["speaker"], g("hearers"), kw["v"], seen=g("hearers"))
        elif tpl in ("plant",):
            e = e_noop()
        elif tpl == "write":
            e = e_ont([kw["writer"]], kw["v"])
        elif tpl == "reveal":
            ref(kw, d, set(SCHEMA) - {"reveal"})
            e = e_reveal(kw["learner"], built[kw["rd"]], g("witnesses"))
        elif tpl == "relay2":
            q = ref(kw, d, {"lie9"})
            if kw["speaker"] not in q["hearers"]:
                raise Bad(f"第{d}日转述者不是第{kw['rd']}日的听者")
            e = _ov(e_relay(kw["speaker"], g("hearers"), q["v"]), g("witnesses"))
        elif tpl == "discover":
            q = ref(kw, d, {"plant"})
            e = e_discover(g("finders"), list(q["about"]), q["v"], g("watchers"))
        elif tpl == "late_letter":
            q = ref(kw, d, {"write"})
            e = e_late(q["writer"], q["reader"], q["v"], g("witnesses"))
        elif tpl == "pretend12":
            q = ref(kw, d, {"lie12"})
            if kw["speaker"] not in q["hearers"]:
                raise Bad(f"第{d}日装作照办的人不是第{kw['rd']}日的听者")
            e = _ov(e_report(kw["speaker"], g("hearers"), [kw["speaker"]], q["v"]), g("witnesses"))
        elif tpl in ("group_ref", "sep_ref"):
            q = ref(kw, d, {"relay"})
            if q["speaker"] != kw["x"] or tuple(sorted(q["hearers"])) != tuple(sorted(kw["y"])):
                raise Bad(f"第{d}日引用的说话人 / 听者与第{kw['rd']}日不符")
            mk = e_report if tpl == "group_ref" else e_sep
            e = mk(kw["speaker"], g("hearers"), g("about"), q["v"])
        else:
            raise Bad(f"未知句式 {tpl}")
        for o_ in obs.get(d, []):   # obs 逐个独立一层（与 narrgen2_ext.build2 同）
            e = _ov(e, [o_])
        e.name = f"d{d}"
        built[d] = e
        evs.append(e)
    return evs


HEAD = re.compile(r"^(?:回头说)?第(\d+)日，(.*)。$")


def parse_story(story, question):
    lines = story.split("\n")
    pl = next(ln for ln in lines if ln.startswith("人物："))
    people = pl[len("人物："):].rstrip("。").split("、")
    dom = next((k for k, D in BT.DOMAINS.items() if question.endswith(D["ask"] + "？")), None)
    if dom is None:
        raise Bad("问句领域无法识别")
    D = BT.DOMAINS[dom]
    m = re.fullmatch(r"到第(\d+)日为止，(.*)" + re.escape(D["ask"]) + "？", question)
    chain_txt = m.group(2)
    chain = [x for x in chain_txt.split("以为") if x]
    if any(c not in people for c in chain):
        raise Bad("问句链里有不在人物表的名字")
    parsed = []
    for ln in lines[lines.index(pl) + 1:]:
        h = HEAD.match(ln)
        if not h:
            raise Bad(f"句首格式不符: {ln}")
        d, body = int(h.group(1)), h.group(2)
        ps = parse_sentence(body, dom, people)
        if not ps:
            raise Bad(f"无法解析: {ln}")
        if len(ps) > 1:
            raise Bad(f"解析不唯一({len(ps)}): {ln} → {[p[0] for p in ps]}")
        parsed.append((d, *ps[0]))
    parsed.sort(key=lambda x: x[0])
    if len({d for d, _, _ in parsed}) != len(parsed):
        raise Bad("日子重复")
    return people, chain, parsed


def text_gold(story, question):
    people, chain, parsed = parse_story(story, question)
    evs = build_all(parsed, people)
    res = check("", INIT, evs, chain, show=False)
    return res["pref"][len(chain)][0], res["r"], chain


def check_item(it):
    """→ (ok, why)。两版都从文字重建，金标与有效阶须与记录一致。"""
    try:
        for ver in "AB":
            X = it[ver]
            g, r, chain = text_gold(X["story"], X["question"])
            if g != X["gold"] or r != X["r"]:
                return False, f"{ver}: 文本重建 gold={g} r={r}，记录 gold={X['gold']} r={X['r']}"
            if chain != it["chain"]:
                return False, f"{ver}: 问句链不符"
    except Bad as e:
        return False, str(e)
    return True, ""


if __name__ == "__main__":
    import json
    bad = n = 0
    for f in sys.argv[1:]:
        for line in open(f):
            it = json.loads(line)
            ok, why = check_item(it)
            n += 1
            if not ok:
                bad += 1
                print(it["pair_id"], why)
    print(f"textcheck_v2：{n} 对，{bad} 处不一致")
