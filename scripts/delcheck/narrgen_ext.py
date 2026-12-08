"""narrgen 用的 delcheck 扩展构造器（只新增，不改 delcheck.py 的判定逻辑；全部由 delcheck 原构造器或 Ev 组合而成）。

新增：
- witnessed(ev, ws)      给任一事件加若干「知情的暗中旁听者」（互相知道彼此在场；= 多次 overheard）
- staged2               设计偷听，陪演者 / 通风者可为多人
- eav2                  偶然偷听，偷听者可为多人且互知
- pretend               装不知道（S3，D20）：说者对听者显露一个自己并不持有的看法（= report about 自己）
- smear                 离间（S4，D37）：说者对听者转告「p 的行为」，显露 p 以为 q 以为 v（= report about [p,q]）
- intel                 反间传递（S5，D29）：受骗者把假情报呈给上司，被暗中听见（= eav2）
- misaddr2              错认受话人 + 暗中知情旁听者（S6，D15）
- caught                撞破秘密（S7，D59）：被撞破者私下改了 X，撞破者当场看见，两人互知；暗处有人看见（= tell + eaves）
- bluff                 诈知（S8，D60）：说者当众诈称早已得知 v，在场众人互知这句话（= 群体 report about 自己）
- group_report          G3 组用：说者当着一群人说起某人的行为（行为显露其看法）
- sep_report            G3 挡住句：说者分头私下告诉每个听者同一件事（听者彼此不知）
"""
from __future__ import annotations
from delcheck import Ev, tell, report, letter, misaddressed, relay, lie, eaves_secret, ont, overheard  # noqa: F401


def _ls(x):
    if x is None:
        return []
    return [x] if isinstance(x, str) else list(x)


def witnessed(ev, ws):
    # delfix：一次传整张名单（互知）；原来逐个调用在旧 overheard 里靠共用自环实现互知，新 overheard 须一次传 list
    return overheard(ev, _ls(ws))


def staged2(name, speaker, partners, eaves, v, tipsters=()):
    """设计偷听：speaker 与 partners（知情陪演）故意说给 eaves 听；tipsters 通风报信（知情不在场）。
    与 delcheck.staged 同一点结构，只把陪演 / 通风扩成多人。"""
    partners, tipsters = _ls(partners), _ls(tipsters)
    insiders = [speaker] + partners + tipsters
    E = {"S": {**{i: "S" for i in insiders}, eaves: "O"},
         "O": {eaves: "O", speaker: "P", **{p: "P" for p in partners}},
         "P": {speaker: "P", **{p: "P" for p in partners}}}
    return Ev(name, "STAGED", {"S": {}, "O": {"X": v}, "P": {"X": v}}, "S", E)


def eav2(name, speaker, hearers, eaves, v):
    """偶然偷听（多名偷听者互知）：说者真诚对 hearers 说 v；说者与听者不知有人在听。证言不改现实。"""
    grp = [speaker, *_ls(hearers)]
    ev_ = _ls(eaves)
    E = {"A": {**{h: "H" for h in grp}, **{e: "O" for e in ev_}},
         "H": {h: "H" for h in grp},
         "O": {**{e: "O" for e in ev_}, **{h: "H" for h in grp}}}
    return Ev(name, "EAV", {"A": {}, "H": {"X": v}, "O": {"X": v}}, "A", E)


def pretend(name, speaker, hearers, v, witnesses=()):
    return witnessed(report(name, speaker, _ls(hearers), speaker, v), witnesses)


def smear(name, speaker, hearers, p, q, v, witnesses=()):
    return witnessed(report(name, speaker, _ls(hearers), [p, q], v), witnesses)


def intel(name, speaker, hearers, eaves, v):
    return eav2(name, speaker, hearers, eaves, v)


def misaddr2(name, speaker, intended, hearer, v, witnesses=()):
    return witnessed(misaddressed(name, speaker, intended, hearer, v), witnesses)


def caught(name, catcher, owner, v, eaves=()):
    ev_ = _ls(eaves)
    return tell(name, [owner, catcher], v, eaves=ev_ if ev_ else None)


def bluff(name, speaker, hearers, v):
    return report(name, speaker, _ls(hearers), speaker, v)


def group_report(name, speaker, hearers, about, v):
    return report(name, speaker, _ls(hearers), about, v)


def sep_report(name, speaker, hearers, about, v):
    """G3 挡住句（试跑 p6 后加）：说者分头私下告诉每个听者「about 以为 v」（行为显露）。
    听者各自知道，但不知道别人也听到了：h 的点 R_h 上，别的听者没有边（= skip，信念不变）。
    所以对链 c1→c2→…：c1 以为 c2 没听到 → 挡住；而文本上与 group_report 人名集合相同。"""
    chain = [about] if isinstance(about, str) else list(about)
    hs = _ls(hearers)
    pts = {"A": {}, "RS": {}}
    E = {"A": {speaker: "RS", **{h: f"R_{h}" for h in hs}}, "RS": {speaker: "RS", chain[0]: "K0"}}
    for h in hs:
        pts[f"R_{h}"] = {}
        E[f"R_{h}"] = {h: f"R_{h}", chain[0]: "K0"}
    for i, p in enumerate(chain):
        pts[f"K{i}"] = {"X": v} if i == len(chain) - 1 else {}
        E.setdefault(f"K{i}", {})[p] = f"K{i}"
        if i + 1 < len(chain):
            E[f"K{i}"][chain[i + 1]] = f"K{i + 1}"
    return Ev(name, "SEPREP", pts, "A", E)


def letter2(name, writer, reader, courier, orig, fake, accomplices=()):
    return letter(name, writer, reader, courier, orig, fake=fake, accomplices=_ls(accomplices))


CTORS = dict(tell=tell, ont=ont, relay=relay, lie=lie, eaves_secret=eaves_secret, report=report,
             staged2=staged2, eav2=eav2, pretend=pretend, smear=smear, intel=intel, misaddr2=misaddr2,
             caught=caught, bluff=bluff, group_report=group_report, letter2=letter2,
             sep_report=sep_report)


def build(spec):
    """spec = {"ctor": 名, "kw": {...}} → Ev（回放用）。"""
    return CTORS[spec["ctor"]](**spec["kw"])
