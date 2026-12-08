"""exp015 v2 · G-a 交叉核（由 v1 certify_del.py 复制后改：事件由 narrgen2_ext.build2 构造，处理跨句 ref 与 obs）：独立实现的显式乘积更新（BMS product update），用 certify._result 计有效阶。

与 delcheck.belief 的区别：delcheck 对每个事件「沿路径走单值边、取后置条件」逐事件合成；
本文件真的构造认知模型序列 M0 ⊗ E1 ⊗ E2 …：世界 = 历史（各事件所取动作点的元组），
关系 R_a 为集合，(w,p) R_a (w',p') ⇔ w R_a w' 且 p→_a p'（缺省边 = skip，skip 点人人自指）；
只保留从实际世界经任意人可达的世界。信念 = 沿链各人的关系取可达世界集；若集合里值不唯一则报错。
支持 s_j = p_j 所到世界的历史里最后一个带 X 后置条件的事件下标。
事件模型本身仍由 narrgen_ext 构造器给出（共用的是「文本 → 事件」，核的是语义计算）。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "delcheck"))
import narrgen2_ext as N2  # noqa: E402

_spec = importlib.util.spec_from_file_location("recert_certify", ROOT / "_build" / "recert" / "certify.py")
certify = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(certify)

INIT_V = "（无）"


def _edge(ev, p, a):
    if p == "skip":
        return "skip"
    return ev.edges.get(p, {}).get(a, "skip")


def product_model(evs, agents, depth):
    """返回 (actual, R, val)：R[a][w] = 可达世界集合；val[w] = (X 值, 支持事件下标或 None)。
    只保留从实际世界经 ≤ depth 步（任意 agents 中的人）可达的世界：深度 ≤ depth 的路径在新模型里的投影
    仍是旧模型里深度 ≤ depth 的路径，所以对长度 ≤ depth 的信念链是精确的。"""
    W0 = ()
    R = {a: {W0: {W0}} for a in agents}
    val = {W0: (INIT_V, None)}
    actual = W0
    for i, ev in enumerate(evs):
        new_actual = actual + (ev.actual,)
        newR = {a: {} for a in agents}
        newval = {}
        dist = {new_actual: 0}
        frontier = [new_actual]
        while frontier:
            nxt = []
            for w in frontier:
                old, p = w[:-1], w[-1]
                post = ev.points[p]
                newval[w] = (post["X"], i) if "X" in post else val[old]
                if dist[w] >= depth:
                    continue
                for a in agents:
                    p2 = _edge(ev, p, a)
                    succ = {o2 + (p2,) for o2 in R[a][old]}
                    newR[a][w] = succ
                    for s2 in succ:
                        if s2 not in dist:
                            dist[s2] = dist[w] + 1
                            nxt.append(s2)
            frontier = nxt
        R, val, actual = newR, newval, new_actual
    return actual, R, val


def believe(actual, R, val, path):
    cur = {actual}
    for a in path:
        nxt = set()
        for w in cur:
            nxt |= R[a][w]
        cur = nxt
    vs = {val[w] for w in cur}
    if len({v for v, _ in vs}) != 1:
        raise ValueError(f"信念不唯一：{vs}")
    return next(iter(vs))


def certify_specs(specs, chain):
    evs, built = [], {}
    for s in specs:
        e = N2.build2(s, built)
        built[s["id"]] = e
        evs.append(e)
    agents = sorted(set(chain))   # 链与后缀只走链上人
    actual, R, val = product_model(evs, agents, len(chain))
    n = len(chain)
    pref = [believe(actual, R, val, chain[:j]) for j in range(1, n + 1)]
    s = [sup for _, sup in pref]
    locs = [v for v, _ in pref]
    real = val[actual][0]
    res = certify._result(chain, s, locs, real)
    res["suffix"] = [believe(actual, R, val, chain[j:])[0] for j in range(1, n)]
    res["L0"] = real
    res["strong"] = res["gold"] not in ([real] + locs[:-1] + res["suffix"])
    res["prefix_ok"] = res["gold"] not in ([real] + locs[:-1])
    return res


def cross_check(item):
    """返回 (一致?, 说明)。两版的 r 与金标都须与 delcheck 记录一致。"""
    out = []
    for ver in "AB":
        X = item[ver]
        try:
            c = certify_specs(X["specs"], item["chain"])
        except ValueError as e:
            return False, f"{ver}: {e}"
        if c["r"] != X["r"] or c["gold"] != X["gold"]:
            out.append(f"{ver}: certify r={c['r']} gold={c['gold']} vs delcheck r={X['r']} gold={X['gold']}")
        if item["group"] == "strong" and not c["strong"]:
            out.append(f"{ver}: certify 判强判据不满足")
        if item["group"] == "prefix" and not (c["prefix_ok"] and c["gold"] in c["suffix"]):
            out.append(f"{ver}: certify 判前缀组判据不满足")
    return (not out), "; ".join(out)
