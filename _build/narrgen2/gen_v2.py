"""exp015 v2 · 叙事骨架高阶题生成器（12 骨架 × 3/4 阶，成对题；由 v1 gen.py 复制后改，v1 原件不动）。

v2 相对 v1（修订记录见 exp015 readme 第九节 v2·* 各行）：
- 非 G3 顶层 = 跨句组合「装置句 D + 后来的引用句 R」：R 只用「第 d 日」引用 D，不写值；D 单独沿全链一律不支持，
  支持事件是 R。S1–S8：R = 摸底 reveal（c1 事后得知 D 的实情，可带一名当时暗中目击的 c2）；
  S9 死间（D=骗自己人，R=真诚转述）、S10 栽赃（D=放证物，R=众人搜出）、S11 时间差消息（D=写信，中间改主意，R=信迟到）、
  S12 计中计（D=被识破的谎话，R=装作照办）。
- G3：装置 DG（n−1 阶跨句组合，没有则退回 v1 单句装置）；顶层当众讲话只写「c_n 是照第 d 日 x 跟 y 说的那番话去安排的」，
  值留在被引用的 relay 句里；挡住句同样只引用日子。
- 难负例：挡住组合优先取顶层组合的对调版布局；另放「D 布局支持剩余链、R 不对」与无 R 的同布局 D。
- 时间平移核：把顶层 R 挪到其所指 D 紧后（S11 在中间改动句之后），两版金标与支持结构须不变，否则重抽。

用法：
  uv run python gen_v2.py --selftest
  uv run python gen_v2.py --version v2 --split dev --n-pairs 20 --out v2/dev.jsonl
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "delcheck"))
sys.path.insert(0, str(HERE))

from delcheck import check, belief  # noqa: E402
import narrgen_ext as NX  # noqa: E402,F401
import narrgen2_ext as N2  # noqa: E402
import behavior_templates_v2 as BT  # noqa: E402
import certify_del_v2 as CD  # noqa: E402

SKELS = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10", "S11", "S12"]
SKEL_NAME = {"S1": "设计偷听", "S2": "拆信换信", "S3": "装不知道", "S4": "离间", "S5": "反间传递",
             "S6": "错认受话人", "S7": "撞破秘密", "S8": "诈知", "S9": "死间", "S10": "栽赃",
             "S11": "时间差消息", "S12": "计中计"}
V1_CTOR = {"S1": "staged2", "S2": "letter2", "S3": "pretend", "S4": "smear2", "S5": "intel",
           "S6": "misaddr2", "S7": "caught", "S8": "bluff"}
# 新骨架：(D 构造器, D 模板, R 构造器, R 模板)
NEW = {"S9": ("lie", "lie9", "relay2", "relay2"), "S10": ("noop", "plant", "discover", "discover"),
       "S11": ("write", "write", "late_letter", "late_letter"), "S12": ("lie", "lie12", "pretend", "pretend12")}
INIT = "（无）"
DERIVED = {"S10": ["about"], "S11": ["writer", "reader"]}  # R 中取自 D、不写进 R 文本的字段
SEED_BASE = {"pilot": 9_000_000, "v1": 100_000, "v2": 3_000_000, "v3": 5_000_000}  # v2 原 200_000 与 v1 家族重叠，作废后改（第九节）
VAL_OFFSET = 1_000_000
P_PREFIX, P_G3 = 0.3, 0.3
NEST_RE = re.compile("|".join(BT.BELIEF_VERBS))
VALKEYS = ("v", "orig", "fake", "name")


# ───────────────────────── 角色穷举 ─────────────────────────
def _rest(P, used):
    return [x for x in P if x not in used]


def _subs(P, used, lo, hi):
    R = _rest(P, used)
    for k in range(lo, hi + 1):
        for c in itertools.combinations(R, k):
            yield list(c)


def enum_v1(skel, P):
    """S1–S8 装置句 D 的角色分配（同 v1；S4 改 smear2：about = [p] 或 [p, q]）。"""
    perm = itertools.permutations
    if skel == "S1":
        for sp, pa, ea in perm(P, 3):
            for tip in _subs(P, (sp, pa, ea), 0, 1):
                yield dict(speaker=sp, partners=[pa], eaves=ea, tipsters=tip)
    elif skel == "S2":
        for w, r, c in perm(P, 3):
            for acc in _subs(P, (w, r, c), 0, 1):
                yield dict(writer=w, reader=r, courier=c, accomplices=acc)
    elif skel == "S3":
        for sp in P:
            for hs in _subs(P, (sp,), 1, 2):
                for ws in _subs(P, [sp, *hs], 0, 1):
                    yield dict(speaker=sp, hearers=hs, witnesses=ws)
    elif skel == "S4":
        for sp in P:
            for ab in itertools.chain(([p] for p in P if p != sp), ([p, q] for p, q in perm(_rest(P, [sp]), 2))):
                for hs in _subs(P, [sp, *ab], 1, 1):
                    for ws in _subs(P, [sp, *ab, *hs], 0, 1):
                        yield dict(speaker=sp, hearers=hs, about=ab, witnesses=ws)
    elif skel == "S5":
        for sp, h in perm(P, 2):
            for ev in _subs(P, (sp, h), 1, 2):
                yield dict(speaker=sp, hearers=[h], eaves=ev)
    elif skel == "S6":
        for sp, it, hr in perm(P, 3):
            for ws in _subs(P, (sp, it, hr), 0, 1):
                yield dict(speaker=sp, intended=it, hearer=hr, witnesses=ws)
    elif skel == "S7":
        for c, o in perm(P, 2):
            for ev in _subs(P, (c, o), 0, 2):
                yield dict(catcher=c, owner=o, eaves=ev)
    elif skel == "S8":
        for sp in P:
            for hs in _subs(P, (sp,), 1, 3):
                yield dict(speaker=sp, hearers=hs)


def enum_combo(skel, P, chain):
    """跨句组合 (Dkw, Rkw, mid)。Rkw 只含 R 句里写出的人名；派生字段由 full_R 补。
    reveal 的摸底人限定在 {c1, c2, B0}、目击者 ≤1 人（摸底人不是 c1 的组合一律挡住，取几个够做难负例）。"""
    c1, c2 = chain[0], chain[1]
    if skel in V1_CTOR:
        learners = [c1, c2, "B0"]
        for dkw in enum_v1(skel, P):
            for ln in learners:
                for ws in _subs(P, (ln,), 0, 1):
                    yield dkw, dict(learner=ln, witnesses=ws), None
    elif skel == "S9":
        for m, k in itertools.permutations(P, 2):
            for pa in _subs(P, (m, k), 0, 1):
                dkw = dict(speaker=m, hearers=[k], partners=pa)
                for hs in _subs(P, (m, k), 1, 2):
                    for ws in _subs(P, [m, k, *hs], 0, 1):
                        yield dkw, dict(speaker=k, hearers=hs, witnesses=ws), None
    elif skel == "S10":
        for pl in P:
            for ab in itertools.chain(([p] for p in P if p != pl),
                                      ([p, q] for p, q in itertools.permutations(_rest(P, [pl]), 2))):
                dkw = dict(planter=pl, about=ab)
                for fs in _subs(P, ab[:1], 2, 2):   # 搜出者恰 2 人（模板写「一起」）
                    for ws in _subs(P, [*ab[:1], *fs], 0, 1):
                        yield dkw, dict(finders=fs, watchers=ws), None
    elif skel == "S11":
        for w, r in itertools.permutations(P, 2):
            dkw = dict(writer=w, reader=r)
            for g in _subs(P, (w, r), 0, 1):
                mid = dict(group=[w, *g])
                for ws in _subs(P, (w, r), 0, 2):
                    yield dkw, dict(witnesses=ws), mid
    elif skel == "S12":
        for s, t in itertools.permutations(P, 2):
            dkw = dict(speaker=s, hearers=[t])
            for hs in _subs(P, (t,), 1, 2):
                for ws in _subs(P, [t, *hs], 0, 1):
                    yield dkw, dict(speaker=t, hearers=hs, witnesses=ws), None


def well_defined(skel, dkw, rkw):
    """R 句写出的人名须与所指 D 句一致（例：S9 转述者须是 D 里受骗的人）。"""
    if skel == "S9":
        return rkw["speaker"] in dkw["hearers"] and rkw["speaker"] != dkw["speaker"] and \
            dkw["speaker"] not in rkw["hearers"] + rkw["witnesses"] and rkw["speaker"] not in rkw["hearers"] + rkw["witnesses"] \
            and not set(dkw.get("partners") or []) & set(rkw["witnesses"])
    if skel == "S11":
        return dkw["writer"] not in rkw["witnesses"] and dkw["reader"] not in rkw["witnesses"]
    if skel == "S12":
        return rkw["speaker"] in dkw["hearers"] and rkw["speaker"] not in rkw["hearers"] + rkw["witnesses"]
    if skel == "S10":
        # delfix（P0-2）：布置者知道证物是假的，不能混进「搜出者」（搜出者按证物推断）
        return dkw["about"][0] not in rkw["finders"] + rkw["watchers"] and not set(rkw["finders"]) & set(rkw["watchers"]) \
            and dkw["planter"] not in rkw["finders"]
    if skel in V1_CTOR:   # 暗中目击者不能本来就是 D 里写明的当事人
        return rkw["learner"] not in rkw["witnesses"] and not set(names_in(dkw)) & set(rkw["witnesses"])
    return True


def d_spec_parts(skel, dkw, v, v2=None):
    """D 的 (ctor, kw, tpl)。"""
    kw = dict(dkw, name="")
    if skel in V1_CTOR:
        if skel == "S2":
            kw["orig"], kw["fake"] = v, v2
        else:
            kw["v"] = v
        return V1_CTOR[skel], kw, V1_CTOR[skel]
    dc, dt, _, _ = NEW[skel]
    kw["v"] = v
    if skel == "S12":
        kw["seen_through"] = list(dkw["hearers"])
    if dc == "noop":
        return "noop", kw, dt
    if skel == "S9":
        kw["partners"] = list(dkw.get("partners") or [])
    return dc, kw, dt


def d_value(skel, dkw_full):
    return dkw_full.get("fake") if skel == "S2" else dkw_full["v"]


def r_spec_parts(skel, dkw_full, rkw):
    """R 的 (ctor, kw, tpl)；派生字段（值、S9 sources、S10 about、S11 writer）取自 D。"""
    kw = dict(rkw, name="")
    if skel in V1_CTOR:
        return "reveal", kw, "reveal"
    _, _, rc, rt = NEW[skel]
    if skel == "S9":
        kw.update(v=dkw_full["v"])   # 听者不知话的来源：不带 sources（v2·新骨架修订）
    elif skel == "S10":
        kw.update(v=dkw_full["v"], about=list(dkw_full["about"]))
    elif skel == "S11":
        kw.update(v=dkw_full["v"], writer=dkw_full["writer"], reader=dkw_full["reader"])
    elif skel == "S12":
        kw.update(v=dkw_full["v"])
    return rc, kw, rt


_UID = itertools.count()


def spec(ctor, kw, tpl=None, t=0, extra=None, ref=None, obs=None):
    return {"ctor": ctor, "kw": kw, "tpl": tpl or ctor, "t": t, "extra": extra or {},
            "id": f"s{next(_UID)}", "ref": ref, "obs": list(obs or [])}


def combo_specs(skel, dkw, rkw, mid, vals, tt):
    """组合 → [D, (mid), R] 三个 spec（R.ref = D.id；带目击者的 reveal 让 D 的实际事件也加上该人为暗中旁听者）。"""
    c, kw, tpl = d_spec_parts(skel, dkw, *vals[:2])
    obs = rkw.get("witnesses") if skel in V1_CTOR else None
    D = spec(c, kw, tpl, tt(), obs=obs)
    out = [D]
    if mid is not None:
        out.append(spec("ont", dict(name="", group=list(mid["group"]), v=vals[2]), "ont", tt()))
    rc, rk, rt = r_spec_parts(skel, kw, rkw)
    out.append(spec(rc, rk, rt, tt(), ref=D["id"]))
    return out


# ───────────────────────── 事件构建与评估 ─────────────────────────
def build_events(specs):
    evs, built, idx = [], {}, {}
    for i, s in enumerate(specs):
        s2 = dict(s)
        if s.get("ref") is not None and s["ctor"] == "reveal":
            s2["ref"] = s["ref"]
        e = N2.build2(s2, built)
        e.name = f"e{i}"
        evs.append(e)
        built[s["id"]] = e
        idx[s["id"]] = i
    return evs


def evaluate(specs, chain):
    evs = build_events(specs)
    res = check("", INIT, evs, chain, show=False)
    n = len(chain)
    res["gold"] = res["pref"][n][0]
    res["sups"] = [s for _, s in res["pref"]]
    res["suffix_vals"] = [v for v, _ in res["suff"]]
    res["drop_vals"] = [belief(INIT, evs, chain[:j] + chain[j + 1:])[0] for j in range(1, n - 1)]
    return res


def reach_combo(skel, combo, chain, only_d=False):
    dkw, rkw, mid = combo
    specs = combo_specs(skel, dkw, rkw, mid, ["V", "W", "U"], lambda: 0)
    if only_d:
        specs = specs[:1]
    evs = build_events(specs)
    x, sup = belief(INIT, evs, chain)
    if sup == "init":
        return None
    if not only_d and sup != f"e{len(specs) - 1}":
        return ("non-R", x)
    return x


def names_in(kw):
    out = []
    for k, x in kw.items():
        if k in VALKEYS:
            continue
        for y in ([x] if isinstance(x, str) else x):
            out.append(y)
    return out


def swap_kw(kw, a, b):
    def sw(y):
        return b if y == a else a if y == b else y
    out = {}
    for k, x in kw.items():
        if k in VALKEYS or not isinstance(x, (str, list)):
            out[k] = x
        elif isinstance(x, str):
            out[k] = sw(x)
        else:
            out[k] = [sw(y) for y in x]
    return out


def mapkw(kw, M):
    out = {}
    for k, x in kw.items():
        if k in VALKEYS or not isinstance(x, (str, list)):
            out[k] = x
        else:
            out[k] = M.get(x, x) if isinstance(x, str) else [M.get(y, y) for y in x]
    return out


def _key(combo):
    d, r, m = combo
    return json.dumps([d, r, m], sort_keys=True)


_CACHE = {}


def combo_table(skel, k):
    """抽象人名：链 C0..C(k-1)、旁人 B0 B1。返回 (sup, blk, cand)：
    sup = 支持全链（支持事件是 R、D 单独不支持）的组合；blk = 挡住的组合；
    cand = [(combo, where∈{"D","R"}, x, y)]：在 D 句或 R 句里对调 x、y 后仍良定、且全链值改变（含变挡住）。"""
    key = (skel, k)
    if key in _CACHE:
        return _CACHE[key]
    chain = [f"C{i}" for i in range(k)]
    P = chain + ["B0", "B1"]
    sup, blk, cand = [], [], []
    for combo in enum_combo(skel, P, chain):
        dkw, rkw, mid = combo
        if not well_defined(skel, dkw, rkw):
            continue
        ra = reach_combo(skel, combo, chain)
        if isinstance(ra, tuple):
            continue
        if ra is None:
            blk.append(combo)
            continue
        if reach_combo(skel, combo, chain, only_d=True) is not None:
            continue
        sup.append(combo)
        for where, kw in (("D", dkw), ("R", rkw)):
            for x, y in itertools.combinations(sorted(set(names_in(kw))), 2):
                c2 = (swap_kw(dkw, x, y), rkw, mid) if where == "D" else (dkw, swap_kw(rkw, x, y), mid)
                if not well_defined(skel, c2[0], c2[1]):
                    continue
                rb = reach_combo(skel, c2, chain)
                if isinstance(rb, tuple) or rb == ra:
                    continue
                cand.append((combo, where, x, y))
    _CACHE[key] = (sup, blk, cand)
    return _CACHE[key]


def v1_device_table(skel, k):
    """G3 退回用：v1 式单句装置（S1–S8）支持 k 阶链的分配。"""
    chain = [f"C{i}" for i in range(k)]
    P = chain + ["B0", "B1"]
    sup = []
    if skel not in V1_CTOR:
        return sup
    for dkw in enum_v1(skel, P):
        c, kw, _ = d_spec_parts(skel, dkw, "V", "W")
        evs = build_events([spec(c, kw)])
        if belief(INIT, evs, chain)[1] != "init":
            sup.append(dkw)
    return sup


def swap_combo(combo, where, x, y):
    d, r, m = combo
    if where == "D":
        return swap_kw(d, x, y), r, m
    return d, swap_kw(r, x, y), m


def map_combo(combo, M):
    d, r, m = combo
    return mapkw(d, M), mapkw(r, M), (mapkw(m, M) if m is not None else None)


# ───────────────────────── 组装一对 ─────────────────────────
class Fail(Exception):
    pass


def render_sentence(s, D, days_by_id=None, spec_by_id=None):
    kw = dict(s["kw"], **s["extra"])
    if s.get("ref") is not None and days_by_id is not None:
        kw["rd"] = days_by_id[s["ref"]]
        if s["tpl"] in ("group_ref", "sep_ref"):
            q = spec_by_id[s["ref"]]["kw"]
            kw["x"], kw["y"] = q["speaker"], q["hearers"]
    elif "rd" not in kw:
        kw["rd"] = 0
        kw.setdefault("x", "某人")
        kw.setdefault("y", ["某人"])
    return BT.render(s["tpl"], kw, D, s["t"])


def nest_hits(text):
    return len(NEST_RE.findall(text))


def _try_pair(skel, n, dom, rng, prefix_group, g3):
    D = BT.DOMAINS[dom]
    pool = rng.choice([BT.TIANGAN, BT.CNAMES])
    people = rng.sample(pool, n + 6)
    chain, byst, oth = people[:n], people[n:n + 2], people[n + 2:]
    vals = rng.sample(D["pool"], len(D["pool"]))
    vi = iter(vals)
    used = [0]

    def nv():
        used[0] += 1
        try:
            return next(vi)
        except StopIteration:
            raise Fail("values")

    def spare(k):
        return len(vals) - used[0] - (3 * n - 3) >= k

    tt = lambda: rng.randrange(1 << 16)  # noqa: E731
    init = spec("tell", dict(name="", group=list(people), v=nv()), tpl="tell_public", t=tt())
    units = []      # [(tag, [specs…])]：同一单元内次序固定
    nmid = 1 if skel == "S11" else 0

    def cvals():
        return [nv() for _ in range(2 + nmid)]

    if not g3:
        sup, blk, cand = combo_table(skel, n)
        if not cand:
            raise Fail("no-cand")
        M = {f"C{i}": c for i, c in enumerate(chain)} | {"B0": byst[0], "B1": byst[1]}
        combo, where, x, y = rng.choice(cand)
        comboB = swap_combo(combo, where, x, y)
        decoys = [c for c in sup if _key(c) not in (_key(combo), _key(comboB))
                  and _key((c[0], {}, None)) != _key((combo[0], {}, None))]
        if not decoys:
            raise Fail("no-decoy")
        U1 = combo_specs(skel, *map_combo(rng.choice(decoys), M), cvals(), tt)
        UT = combo_specs(skel, *map_combo(combo, M), cvals(), tt)
        units += [("D1", U1), ("TOP", UT)]
        sx, sy = M[x], M[y]
        swap_at = 0 if where == "D" else len(UT) - 1
        # 难负例：挡住组合（优先取对调版布局 comboB，若它是挡住的）
        hard = []
        if _key(comboB) in {_key(c) for c in blk}:
            hard.append(comboB)
        same_r = [c for c in blk if c[1] == combo[1]]
        same_d = [c for c in blk if c[0] == combo[0]]
        for tag, prob in (("D0", 1.0), ("D0b", 0.5)):
            if rng.random() < prob and spare(2 + nmid):
                pick = None
                r = rng.random()
                if hard and r < 0.4:
                    pick = hard[0]
                elif same_r and r < 0.7:
                    pick = rng.choice(same_r)
                elif same_d and r < 0.85:
                    pick = rng.choice(same_d)
                elif blk:
                    pick = rng.choice(blk)
                if pick is not None:
                    units.append((tag, combo_specs(skel, *map_combo(pick, M), cvals(), tt)))
        # 无 R 的同布局 D（字面上与顶层 D 一样的布局，只是没人事后引用它）
        if rng.random() < 0.5 and spare(2):
            lone = combo_specs(skel, *map_combo(combo, M), cvals(), tt)[:1]
            lone[0]["obs"] = []
            units.append(("Dlone", lone))
        top_r = UT[-1]
        top_g = None
    else:
        sup, blk, _ = combo_table(skel, n - 1)
        M = {f"C{i}": c for i, c in enumerate(chain[:n - 1])} | {"B0": byst[0], "B1": byst[1]}
        if sup:
            UG = combo_specs(skel, *map_combo(rng.choice(sup), M), cvals(), tt)
        else:
            vsup = v1_device_table(skel, n - 1)
            if not vsup:
                raise Fail("no-g3-device")
            c, kw, tpl = d_spec_parts(skel, mapkw(rng.choice(vsup), M), nv(), nv())
            UG = [spec(c, kw, tpl, tt())]
        units.append(("DG", UG))
        top_g = UG[-1]
        hs = chain[:n - 1] + [byst[0]]
        rng.shuffle(hs)

        def ref_unit(tag, tpl, hearers, about):
            a, b = rng.sample(oth, 2)
            Q = spec("relay", dict(name="", speaker=a, hearers=[b], v=nv()), "relay", tt())
            ctor = "group_report" if tpl == "group_ref" else "sep_report"
            Rr = spec(ctor, dict(name="", speaker=rng.choice([o for o in oth if o not in (a, b)]), hearers=list(hearers),
                                 about=[about], v=Q["kw"]["v"]), tpl, tt(), ref=Q["id"])
            return (tag, [Q, Rr])
        units.append(ref_unit("D1", "group_ref", hs, chain[-1]))
        UT = ref_unit("TOP", "group_ref", hs, chain[-1])
        units.append(UT)
        UT = UT[1]
        top_r = UT[-1]
        sx, sy = chain[-1], byst[0]
        swap_at, where = 1, "R"
        if blk and rng.random() < 0.5 and spare(3 + nmid):
            units.append(("D0", combo_specs(skel, *map_combo(rng.choice(blk), M), cvals(), tt)))
        for tag, prob in (("R0", 1.0), ("R0b", 0.5)):
            if rng.random() < prob and spare(1):
                hs0 = chain[:n - 1] + [chain[-1]]
                rng.shuffle(hs0)
                units.append(ref_unit(tag, "group_ref", hs0, byst[0]))
        for tag, prob in (("Rs", 1.0), ("Rsb", 0.5)):
            if rng.random() < prob and spare(1):
                hs0 = chain[:n - 1] + [byst[0]]
                rng.shuffle(hs0)
                units.append(ref_unit(tag, "sep_ref", hs0, chain[-1]))
        for tag, prob in (("Rc", 1.0), ("Rcb", 0.5)):
            if rng.random() < prob and spare(1):
                miss = rng.randrange(n - 1)
                hs0 = [c for k, c in enumerate(chain[:n - 1]) if k != miss] + list(byst)
                rng.shuffle(hs0)
                units.append(ref_unit(tag, "group_ref", hs0, chain[-1]))

    # 设置句（同 v1）：现实、L1..L(top)、后缀、跳层
    setters = [spec("ont", dict(name="", group=rng.sample(oth, 2), v=nv()), t=tt())]
    top_layer = n - 1 if not g3 else n - 2
    for k in range(1, top_layer + 1):
        sp = rng.choice(oth + byst)
        if k == 1:
            setters.append(spec("relay", dict(name="", speaker=sp, hearers=[chain[0]], v=nv()), t=tt()))
        else:
            setters.append(spec("report", dict(name="", speaker=sp, hearers=[chain[0]], about=chain[1:k], v=nv()), t=tt()))
    suff_specs = []
    for j in range(1, n):
        sp = rng.choice(oth)
        sub = chain[j:]
        if len(sub) == 1:
            suff_specs.append((j, spec("relay", dict(name="", speaker=sp, hearers=[sub[0]], v=nv()), t=tt())))
        else:
            suff_specs.append((j, spec("report", dict(name="", speaker=sp, hearers=[sub[0]], about=sub[1:], v=nv()), t=tt())))
    for j in range(1, n - 1):
        path = chain[:j] + chain[j + 1:]
        setters.append(spec("report", dict(name="", speaker=rng.choice(oth + byst), hearers=[path[0]], about=path[1:],
                                           v=nv()), t=tt()))
    distract = []
    for _ in range(rng.randint(1, 2)):
        a, b = rng.sample(oth + byst, 2)
        distract.append(spec("relay", dict(name="", speaker=a, hearers=[b], v=rng.choice(vals[:2 * n + 4])), t=tt()))
    gossip = None
    if rng.random() < 0.7:
        a, b = rng.sample(oth, 2)
        named = list(chain)
        rng.shuffle(named)
        gossip = spec("report", dict(name="", speaker=a, hearers=[b], about=[rng.choice(chain)],
                                     v=rng.choice(vals[:2 * n + 4])), tpl="gossip", t=tt(), extra=dict(named=named))

    skip_orders = list(range(1, n))
    rng.shuffle(skip_orders)
    skip_choices = skip_orders if prefix_group else [None]
    tags = [t for t, _ in units]
    for skip in skip_choices:
        for _ in range(12):
            # 顶层块：各单元内部次序固定、单元间随机交织；约束：诱饵 D1 的末句早于 TOP 的末句
            seq = []
            for tag, us in units:
                pos = 0
                for s in us:
                    pos = rng.randint(pos, len(seq))
                    seq.insert(pos, s)
                    pos += 1
            d1_last = units[tags.index("D1")][1][-1]
            if seq.index(d1_last) > seq.index(top_r):
                continue
            mids = list(seq)
            rest = setters + [s for j, s in suff_specs if j != skip] + distract
            rng.shuffle(rest)
            after = rng.random() < 0.5
            for s in rest:
                lo = len(mids) if after else 1
                seq.insert(rng.randint(min(lo, len(seq)), len(seq)), s)
            if gossip is not None:
                seq.insert(rng.randint(max(0, len(seq) - 2), len(seq)), gossip)
            seqA = [init] + seq
            iswap = seqA.index(UT[swap_at])
            seqB = list(seqA)
            seqB[iswap] = dict(seqA[iswap], kw=swap_kw(seqA[iswap]["kw"], sx, sy))
            # D 句对调时，R 里取自 D 的派生字段（不写进 R 的文本）跟着变
            if not g3 and where == "D" and skel in DERIVED:
                iR = seqA.index(UT[-1])
                kR = dict(seqA[iR]["kw"])
                for k in DERIVED[skel]:
                    kR[k] = swap_kw({k: kR[k]}, sx, sy)[k]
                seqB[iR] = dict(seqA[iR], kw=kR)
            # reveal 的目击者也写进 D 的 obs：R 句对调目击者时 D 的 obs 跟着变（obs 不出现在 D 的文本里）
            if not g3 and skel in V1_CTOR and swap_at == len(UT) - 1:
                iD = seqA.index(UT[0])
                seqB[iD] = dict(seqA[iD], obs=list(seqB[iswap]["kw"].get("witnesses") or []))
            ra, rb = evaluate(seqA, chain), evaluate(seqB, chain)
            if not (ra["r"] == n and rb["r"] == n and ra["gold"] != rb["gold"]):
                continue
            itop = seqA.index(top_r)
            if ra["sups"][n] != f"e{itop}":
                continue
            if ra["gold"] in ra["drop_vals"] or rb["gold"] in rb["drop_vals"]:
                continue
            if prefix_group:
                if not (ra["prefix_ok"] and rb["prefix_ok"] and not ra["strong"] and not rb["strong"]):
                    continue
            else:
                if not (ra["strong"] and rb["strong"]):
                    continue
            if g3:
                ig = seqA.index(top_g)
                if not (ra["sups"][n - 1] == f"e{ig}" and rb["sups"][n - 1] == f"e{ig}"):
                    continue
            if not time_shift_ok(seqA, seqB, UT, chain, ra, rb):
                continue
            return dict(chain=chain, people=people, dom=dom, A=seqA, B=seqB, i2=iswap, swap=[sx, sy],
                        resA=ra, resB=rb, skip=skip, itop=itop)
    raise Fail("constraints")


def _sup_ids(res, seq):
    return [None if s == "init" else seq[int(s[1:])]["id"] for s in res["sups"]]


def time_shift_ok(seqA, seqB, UT, chain, ra, rb):
    """时间平移核：顶层 R（单元末句）挪到单元前一句紧后；两版金标与各前缀支持事件（按句 id）须不变。"""
    rid, prev = UT[-1]["id"], UT[-2]["id"]
    for seq, res in ((seqA, ra), (seqB, rb)):
        s2 = [s for s in seq if s["id"] != rid]
        r = next(s for s in seq if s["id"] == rid)
        s2.insert(next(i for i, s in enumerate(s2) if s["id"] == prev) + 1, r)
        res2 = evaluate(s2, chain)
        if res2["gold"] != res["gold"] or _sup_ids(res2, s2) != _sup_ids(res, seq):
            return False
    return True


def render_item(core, rng):
    D = BT.DOMAINS[core["dom"]]
    m = len(core["A"])
    days, d = [], 0
    for _ in range(m):
        d += rng.choice([1, 1, 2])
        days.append(d)
    order = list(range(m))
    nflash = rng.choice([0, 1, 1, 2])
    flash = set()
    for _ in range(nflash):
        cands = [i for i in order[1:-1] if i not in flash]
        if not cands:
            break
        f = rng.choice(cands)
        p = order.index(f)
        order.remove(f)
        order.insert(rng.randint(p + 1, len(order)), f)
        flash.add(f)
    allv = []
    for s in core["A"]:
        for k in ("v", "orig", "fake"):
            if k in s["kw"] and s["kw"][k] not in allv:
                allv.append(s["kw"][k])
    opts = list(allv)
    rng.shuffle(opts)
    chain = core["chain"]
    q = f"到第{days[-1]}日为止，" + "".join(f"{c}以为" for c in chain) + D["ask"] + "？"
    out = {}
    for ver in ("A", "B"):
        seq = core[ver]
        dby = {s["id"]: days[i] for i, s in enumerate(seq)}
        sby = {s["id"]: s for s in seq}
        sents = []
        for i in order:
            body = render_sentence(seq[i], D, dby, sby)
            head = f"回头说第{days[i]}日，" if i in flash else f"第{days[i]}日，"
            sents.append(head + body + "。")
        story = "".join(BT.PREAMBLE) + "\n人物：" + "、".join(core["people"]) + "。\n" + "\n".join(sents)
        res = core["res" + ver]
        out[ver] = dict(story=story, sentences=sents, question=q, options=opts, gold=res["gold"],
                        r=res["r"], strong=res["strong"], prefix_ok=res["prefix_ok"],
                        layers=[v for v, _ in res["pref"]], supports=res["sups"], suffix_vals=res["suffix_vals"],
                        specs=seq)
    out["meta"] = dict(days=days, order=order, flash=sorted(flash), i2=core["i2"], swap=core["swap"],
                       text_index_of_swap=order.index(core["i2"]), itop=core["itop"])
    return out


def make_pair(version, split, skel, n, idx, seed, prefix_group, g3, max_tries=400):
    rng = random.Random(f"{version}|{skel}|{n}|{seed}")
    dom = rng.choice(list(BT.DOMAINS))
    last = None
    for t in range(max_tries):
        try:
            core = _try_pair(skel, n, dom, rng, prefix_group, g3)
        except Fail as e:
            last = str(e)
            continue
        item = render_item(core, rng)
        hits = sum(nest_hits(s) >= 2 for ver in "AB" for s in item[ver]["sentences"])
        if hits:
            last = "nest"
            continue
        item.update(pair_id=f"{version}-{split}-{skel}-{n}-{seed}", family=seed, version=version, split=split,
                    skel=skel, n=n, dom=dom, group="prefix" if prefix_group else "strong", g3=g3, tries=t + 1,
                    chain=core["chain"])
        return item
    return dict(fail=last, seed=seed)


def gen_cell(version, split, skel, n, n_pairs, time_limit=1800):
    cell = SKELS.index(skel) * 2 + (n - 3)
    base = SEED_BASE[version] + cell * 10_000 + (VAL_OFFSET if split == "val" else 0)
    frng = random.Random(f"flags|{version}|{split}|{skel}|{n}")
    k_pref, k_g3 = round(P_PREFIX * n_pairs), round(P_G3 * n_pairs)
    fp = [True] * k_pref + [False] * (n_pairs - k_pref)
    fg = [True] * k_g3 + [False] * (n_pairs - k_g3)
    frng.shuffle(fp)
    frng.shuffle(fg)
    t0 = time.time()
    items, fails, seed, fallback = [], [], base, []
    g3_ok = bool(combo_table(skel, n - 1)[0]) or bool(v1_device_table(skel, n - 1))
    if not g3_ok:
        fg = [False] * n_pairs
        fallback.append(dict(at=0, note="无 n−1 阶装置：本格不出 G3"))
    nong3_ok = bool(combo_table(skel, n)[2])
    if not nong3_ok and g3_ok:
        fg = [True] * n_pairs
        fallback.append(dict(at=0, note="无 n 阶跨句对调候选：全格 G3"))
    for i in range(n_pairs):
        while time.time() - t0 < time_limit:
            it = make_pair(version, split, skel, n, i, seed, fp[i], fg[i])
            seed += 1
            if "fail" in it:
                fails.append(dict(seed=it["seed"], why=it["fail"], prefix=fp[i], g3=fg[i]))
                if len([f for f in fails if f["prefix"] == fp[i] and f["g3"] == fg[i]]) > 25:
                    fallback.append(dict(at=i, prefix=fp[i], g3=fg[i]))
                    for j in range(i, n_pairs):
                        if fp[j] == fallback[-1]["prefix"] and fg[j] == fallback[-1]["g3"]:
                            if fp[j]:
                                fp[j] = False
                            else:
                                fg[j] = False
                continue
            items.append(it)
            break
    return items, fails, round(time.time() - t0, 1), g3_ok, fallback


# ───────────────────────── 核查 ─────────────────────────
def diff_is_swap(a, b, x, y):
    tok = "\0"
    sw = a.replace(x, tok).replace(y, x).replace(tok, y)
    return sw == b and a != b


def verify_item(it):
    errs = []
    chain = it["chain"]
    n = len(chain)
    for ver in "AB":
        X = it[ver]
        res = evaluate(X["specs"], chain)
        if res["gold"] != X["gold"] or res["r"] != X["r"] or res["r"] != n:
            errs.append(f"{ver}: replay mismatch / r≠n")
        if X["gold"] not in X["options"]:
            errs.append(f"{ver}: gold not in options")
        if it["group"] == "strong" and not res["strong"]:
            errs.append(f"{ver}: strong criterion")
        if it["group"] == "prefix" and not (res["prefix_ok"] and X["gold"] in res["suffix_vals"]):
            errs.append(f"{ver}: prefix-group criterion")
        if X["gold"] in res["drop_vals"]:
            errs.append(f"{ver}: drop-layer equals gold")
        for s in X["sentences"]:
            if nest_hits(s) >= 2:
                errs.append(f"{ver}: literal nesting: {s}")
        for ln in X["story"].split("\n")[0].split("。"):
            if nest_hits(ln) >= 2:
                errs.append("preamble nesting")
        # 引用句不写值（v2·V1 / V2）：引用句（ref 非空）的文本里不得出现任何选项值
        for i, s in enumerate(X["specs"]):
            if s.get("ref") is not None:
                txt = X["sentences"][it["meta"]["order"].index(i)]
                if any(o in txt for o in X["options"]):
                    errs.append(f"{ver}: 引用句带值: {txt}")
    ok, why = CD.cross_check(it)
    if not ok:
        errs.append(f"乘积更新复核不一致: {why}")
    if it["A"]["gold"] == it["B"]["gold"]:
        errs.append("A/B same gold")
    sa, sb = it["A"]["sentences"], it["B"]["sentences"]
    diffs = [i for i in range(len(sa)) if sa[i] != sb[i]]
    j = it["meta"]["text_index_of_swap"]
    x, y = it["meta"]["swap"]
    if diffs != [j] or not diff_is_swap(sa[j], sb[j], x, y):
        errs.append(f"A/B differ beyond one-sentence swap: {diffs}")
    if it["A"]["options"] != it["B"]["options"] or it["A"]["question"] != it["B"]["question"]:
        errs.append("question/options differ")
    return errs


def selftest():
    import subprocess
    import textcheck_v2 as TC
    problems = []
    names = BT.TIANGAN + BT.CNAMES
    for txt in BT.template_texts():
        for nm in names:
            if nm in txt:
                problems.append(f"模板撞字 {nm}: {txt}")
    for dn, D in BT.DOMAINS.items():
        for v in D["pool"]:
            for nm in names:
                if nm in v:
                    problems.append(f"取值撞字 {nm}: {v}")
    for ln in BT.PREAMBLE:
        if nest_hits(ln) >= 2:
            problems.append(f"前言字面嵌套: {ln}")
    # delcheck 回放：v1 的 S7/S8 例子 + v2 设计手算例，输出须与入库一致
    dc = ROOT / "scripts" / "delcheck"
    for ex, want in (("examples_s78.py", 4), ("examples_v2.py", 14)):
        out = subprocess.run([sys.executable, ex], cwd=dc, capture_output=True, text=True).stdout
        if out.strip() != (dc / ex.replace(".py", "_out.txt")).read_text().strip():
            problems.append(f"{ex} 回放与入库输出不一致")
        if out.count("✓") < want // 2:
            problems.append(f"{ex} 成对未全过")
    n_items, n_tc, nest_total = 0, 0, 0
    items = []
    for skel in SKELS:
        for n in (3, 4):
            for i, (pg, g3) in enumerate([(False, False), (True, True)]):
                it = None
                for s0 in (8_000_000, 8_000_100, 8_000_200):
                    it = make_pair("pilot", "selftest", skel, n, i, s0 + i, pg, g3)
                    if "fail" not in it:
                        break
                if "fail" in it:
                    print(f"  （selftest 注：{skel}-{n} prefix={pg} g3={g3} 出题失败：{it['fail']}）")
                    continue
                items.append((f"selftest:{it['pair_id']}", it))
    for f in sorted(HERE.glob("v2/*.jsonl")):
        for line in f.open():
            it = json.loads(line)
            items.append((f"{f.name}:{it['pair_id']}", it))
    for tag, it in items:
        n_items += 1
        for e in verify_item(it):
            problems.append(f"{tag}: {e}")
        nest_total += sum(nest_hits(s) >= 2 for ver in "AB" for s in it[ver]["sentences"])
        ok, why = TC.check_item(it)
        n_tc += 1
        if not ok:
            problems.append(f"{tag}: 文本→事件核不一致: {why}")
    if problems:
        print("\n".join(problems[:50]))
        print(f"SELFTEST FAIL ({len(problems)} 处)")
        sys.exit(1)
    print(f"已核 {n_items} 对：delcheck 回放一致、金标一致（回放 = 记录）、金标在选项内、两版金标不同、两版只差一句对调、"
          f"引用句不带值、字面嵌套 {nest_total} 处、文本→事件核 {n_tc} 对 0 不一致")
    print("SELFTEST OK")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--version", default="pilot")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--n-pairs", type=int, default=20)
    ap.add_argument("--cells", default="all", help="如 S1-3,S9-4；默认全部 24 格")
    ap.add_argument("--time-limit", type=int, default=1800)
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    cells = [(s, n) for s in SKELS for n in (3, 4)] if a.cells == "all" else \
        [(c.split("-")[0], int(c.split("-")[1])) for c in a.cells.split(",")]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    log = []
    with out.open("w") as fh:
        for skel, n in cells:
            items, fails, secs, g3_ok, fallback = gen_cell(a.version, a.split, skel, n, a.n_pairs, a.time_limit)
            for it in items:
                fh.write(json.dumps(it, ensure_ascii=False) + "\n")
            log.append(dict(cell=f"{skel}-{n}", got=len(items), want=a.n_pairs, fails=len(fails),
                            fail_why={w: sum(f["why"] == w for f in fails) for w in {f["why"] for f in fails}},
                            prefix=sum(it["group"] == "prefix" for it in items), g3=sum(it["g3"] for it in items),
                            g3_possible=g3_ok, fallback=fallback, secs=secs))
            print(json.dumps(log[-1], ensure_ascii=False), flush=True)
    out.with_suffix(".log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
