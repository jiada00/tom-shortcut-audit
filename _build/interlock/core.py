"""exp017 · 层间咬合（interlock）核心：事件规格 → delcheck 事件（含「读时取值」）、金标、咬合链、依赖集。

只 import delcheck / narrgen_ext 的构造器，不改它们。

事件规格（spec，dict）：
  id     唯一名（e1…）
  kind   staged | letter | pretend | intel | misaddr | caught | relay | ont | report
  roles  角色 → 人名或人名列表（见 ROLE_KEYS）
  v      字面值（None = 读时取值）
  sigma  读时取值的来源链 [行动者, (关于谁)]；值 = 该事件之前（被保留的事件里）这条链的信念
  orig   letter 专用：原信里的字面值
  about  report 专用：被透底的人（链）
  t      事件日（整数，时间序）
  tag    生成器内部标签（alpha1 / beta2 / comp / twin / setup / fix），不进文本
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "delcheck"))
from delcheck import belief as _belief, relay, ont, report  # noqa: E402
import narrgen_ext as NX  # noqa: E402

INIT = "（无）"
DUMMY = "◆"
LAZY_KINDS = ("staged", "letter", "pretend", "intel", "misaddr")
DEVICE_KINDS = LAZY_KINDS + ("caught",)
SKEL_OF = {"staged": "S1", "letter": "S2", "pretend": "S3", "intel": "S5", "misaddr": "S6", "caught": "S7"}
KIND_OF = {v: k for k, v in SKEL_OF.items()}
# 读时取值的来源链形状：nested = [行动者, 别人]；single = [行动者]。
# 撒谎类（做戏 / 改信 / 装样子）的内容可以是「行动者所知别人的去处」；真诚类（禀报 / 错认受话人）只能说自己认定的。
SIGMA_SHAPE = {"staged": "nested", "letter": "nested", "pretend": "nested", "intel": "single", "misaddr": "single"}


def _ls(x):
    if x is None:
        return []
    return [x] if isinstance(x, str) else list(x)


def actor(spec):
    """读时取值的行动者（内容由谁决定）。"""
    r = spec["roles"]
    return {"staged": r.get("sp"), "letter": r.get("c"), "pretend": r.get("sp"),
            "intel": r.get("sp"), "misaddr": r.get("sp")}.get(spec["kind"])


def people_of(spec):
    out = []
    for k, x in spec["roles"].items():
        for p in _ls(x):
            if p not in out:
                out.append(p)
    for p in _ls(spec.get("sigma")) + _ls(spec.get("about")):
        if p not in out:
            out.append(p)
    return out


def build(spec, v):
    """spec + 已解出的值 → delcheck Ev。"""
    r, k, nm = spec["roles"], spec["kind"], spec["id"]
    if k == "staged":
        return NX.staged2(nm, r["sp"], [r["pa"]], r["ea"], v, tipsters=_ls(r.get("tp")))
    if k == "letter":
        return NX.letter2(nm, r["w"], r["r"], r["c"], spec["orig"], v, accomplices=_ls(r.get("acc")))
    if k == "pretend":
        return NX.pretend(nm, r["sp"], _ls(r["h"]), v, witnesses=_ls(r.get("wt")))
    if k == "intel":
        return NX.intel(nm, r["sp"], _ls(r["h"]), _ls(r["ea"]), v)
    if k == "misaddr":
        return NX.misaddr2(nm, r["sp"], r["it"], r["hr"], v, witnesses=_ls(r.get("wt")))
    if k == "caught":
        return NX.caught(nm, r["ca"], r["ow"], v, eaves=_ls(r.get("ea")))
    if k == "relay":
        return relay(nm, r["sp"], _ls(r["h"]), v)
    if k == "ont":
        return ont(nm, _ls(r["g"]), v)
    if k == "report":
        return report(nm, r["sp"], _ls(r["h"]), list(spec["about"]), v)
    raise ValueError(k)


def is_lazy(spec):
    return spec.get("v") is None


def resolve(specs, keep=None):
    """按时间序重放（specs 须已按 t 排好）。keep = 保留的 id 集合（None = 全部）。
    返回 [(spec, Ev, 解出的值)]。读时取值：值 = 此前被保留事件下 sigma 链的信念。"""
    out = []
    for s in specs:
        if keep is not None and s["id"] not in keep:
            continue
        if is_lazy(s):
            v = _belief(INIT, [e for _, e, _ in out], s["sigma"])[0]
        else:
            v = s["v"]
        out.append((s, build(s, v), v))
    return out


def belief(specs, chain, keep=None):
    res = resolve(specs, keep)
    v, sup = _belief(INIT, [e for _, e, _ in res], chain)
    return v, sup.split("(")[0]   # overheard 会给事件名加「(某暗中听见)」


def gold(specs, chain):
    return belief(specs, chain)[0]


def supports(spec, path):
    """单个事件（值用占位符）沿 path 走是否落到写值点：即「这一句的布局支持这条链」。"""
    ev = build(spec, DUMMY)   # letter：占位只放在改后的值上，原信值照旧
    return _belief(INIT, [ev], list(path))[0] == DUMMY


def trace(specs, chain):
    """咬合链：从问句链的最后写入者出发，若它是读时取值，就追它 sigma 在该时刻的最后写入者，直到字面句。
    返回 [(id, 走的链)]，顶层在前。"""
    by = {s["id"]: s for s in specs}
    order = [s["id"] for s in specs]
    out = []
    path, upto = list(chain), len(specs)
    while True:
        sub = specs[:upto]
        v, sup = belief(sub, path)
        if sup == "init":
            out.append(("init", path))
            return out
        out.append((sup, path))
        s = by[sup]
        if not is_lazy(s) or not supports(s, path):   # letter 走到原信值 = 字面
            return out
        path, upto = list(s["sigma"]), order.index(sup)


def analyse(specs, chain, kmax=None):
    """必要集 N、最小充分集 k_min（穷举到 kmax）、删句敏感度。"""
    ids = [s["id"] for s in specs]
    g = gold(specs, chain)
    N = [i for i in ids if belief(specs, chain, keep=set(ids) - {i})[0] != g]
    kmax = kmax or len(ids)
    k_min = None
    for k in range(0, kmax + 1):
        hit = False
        for c in itertools.combinations(ids, k):
            if belief(specs, chain, keep=set(c))[0] == g:
                hit = True
                break
        if hit:
            k_min = k
            break
    return dict(gold=g, N=N, k_min=k_min, m=len(ids))


def kmin_at_least(specs, chain, K):
    """只判 k_min ≥ K（比完整穷举快）：任何 < K 的子集都得不到金标。"""
    ids = [s["id"] for s in specs]
    g = gold(specs, chain)
    for k in range(0, K):
        for c in itertools.combinations(ids, k):
            if belief(specs, chain, keep=set(c))[0] == g:
                return False
    return True


def layers(specs, chain):
    """L0..Ln（前缀链的值）与后缀值。"""
    n = len(chain)
    pref = [belief(specs, chain[:j])[0] for j in range(n + 1)]
    suff = [belief(specs, chain[j:])[0] for j in range(1, n)]
    return pref, suff
