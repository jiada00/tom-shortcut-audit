"""delfix 修前的旧语义（overheard / smear2 / reveal），仅用于复算时「回放旧金标」做自检：
patch() 之后重算结果应与已发数据文件里的金标逐对一致，证明复算方法本身没偏。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "delcheck"))
import delcheck as D  # noqa: E402
import narrgen_ext as NX  # noqa: E402
import narrgen2_ext as N2  # noqa: E402


def old_overheard(ev, eaves):
    for w in ([eaves] if isinstance(eaves, str) else list(eaves)):   # 旧版只收单名；list 按逐个调用（与旧 witnessed 同）
        ev.edges.setdefault(ev.actual, {})[w] = ev.actual
        ev.kind += "+EAV"
        ev.name += f"({w}暗中听见)"
    return ev


def old_reveal(name, learner, base, witnesses=()):
    ws = N2._ls(witnesses)
    pre = lambda p: p if p == "skip" else "b:" + p  # noqa: E731
    pts = {"A": {}}
    for p, post in base.points.items():
        if p != "skip":
            pts[pre(p)] = dict(post)
    E = {"A": {learner: pre(base.actual)}}
    for p, row in base.edges.items():
        E[pre(p)] = {a: pre(q) for a, q in row.items()}
    E.setdefault(pre(base.actual), {})
    for w in ws:
        E[pre(base.actual)][w] = pre(base.actual)
    return D.Ev(name, "REVEAL", pts, "A", E)


def old_smear2(name, speaker, hearers, about, v, witnesses=()):
    hs, chain, ws = N2._ls(hearers), N2._ls(about), N2._ls(witnesses)
    pts = {"L": {}, "R": {}}
    E = {"L": {speaker: "L", **{h: "R" for h in hs}, **{w: "L" for w in ws}},
         "R": {speaker: "R", **{h: "R" for h in hs}}}
    cur = "R"
    for i, p in enumerate(chain):
        nxt = f"K{i}"
        E[cur][p] = nxt
        E.setdefault(nxt, {})[p] = nxt
        pts[nxt] = {"X": v} if i == len(chain) - 1 else {}
        cur = nxt
    return D.Ev(name, "SMEAR2", pts, "L", E)


def patch():
    D.overheard = old_overheard
    NX.overheard = old_overheard
    N2.reveal = old_reveal
    N2.smear2 = old_smear2
    N2.CTORS2["smear2"] = old_smear2
