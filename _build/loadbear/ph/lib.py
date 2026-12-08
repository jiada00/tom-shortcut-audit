"""评审② 规则库：可调门 + 可调嵌套深度的倒推求值。只读 Ctx（题面）。"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from functools import lru_cache
from rules import Ctx, mole_fn, uniform, INIT, policy_path

def gate_fn(ev, mode):
    """额外的不递归门：
    spk_static_before：h 收到 s 的指认时，若此前任何一句指认（不论生效与否）对 h 点过 s 的名，就不理（静态，不看 h 当时的认定）。
    spk_ever：只要全篇有人对 h 点过 s（任何时候），h 就不理 s 的指认。"""
    if mode in ("exact", "noaccept", "static", "static_before", "none") or mode.startswith("depth"):
        return mole_fn(ev, mode)
    accs = [(i, f) for i, (k, f) in enumerate(ev) if k == "acc"]
    named_before = lambda h, s, i: any(f["h"] == h and f["z"] == s and j < i for j, f in accs)
    named_ever = lambda h, s, i: any(f["h"] == h and f["z"] == s for j, f in accs)
    test = {"spk_static_before": named_before, "spk_ever": named_ever}[mode]
    Mb, hist = {}, []
    for i, (k, f) in enumerate(ev):
        hist.append(dict(Mb))
        if k == "acc" and not test(f["h"], f["s"], i):
            Mb[f["h"]] = f["z"]
    return lambda h, x, i: hist[i].get(h) == x

def evaluator(c, gate="exact", nest_layers=99, gate_layers=99):
    """val(path)：倒推。第 L 层（顶层 L=0）若 L ≥ nest_layers，则其下层读「故事结束时」的值（不截断时间）。
    gate_layers：只在前 gate_layers 层查门。"""
    D = gate_fn(c.ev, gate)
    t, ev, n = c.t, c.ev, c.n
    @lru_cache(maxsize=None)
    def val(path, upto, L):
        for i in range(upto - 1, -1, -1):
            k, f = ev[i]
            g = L < gate_layers
            if len(path) == 1 and k == "tell" and f["h"] == path[0]:
                if g and D(f["h"], f["s"], i):
                    continue
                return f["v"]
            if len(path) > 1 and k == "see" and f["o"] == path[0] and policy_path(t, f["a"]) == path[1:]:
                if g and D(f["o"], f["a"], i):
                    continue
                v = val(path[1:], i if L + 1 < nest_layers else n, L + 1)
                if v != INIT:
                    return v
        return INIT
    return lambda p: val(tuple(p), n, 0)

def trunc_flat(c, gate="exact", per_option=True):
    """一刀切 + 不嵌套：截到「X 最后一次看见链头」那一刻，链头以下各层一律读截断时刻的终值（不逐层截时间）。
    只有顶层那一句「看见」比一次先后；下层不嵌套。门在截断后的故事里判（门本身仍按 gate）。"""
    D = gate_fn(c.ev, gate)
    t, ev = c.t, c.ev
    def flatval(path, upto):
        # 下层：不嵌套，读 upto 之前「最后一次生效写入」，see 读被看者的值时不截时间（用 upto 的终值）
        @lru_cache(maxsize=None)
        def fv(p):
            for i in range(upto - 1, -1, -1):
                k, f = ev[i]
                if len(p) == 1 and k == "tell" and f["h"] == p[0] and not D(f["h"], f["s"], i):
                    return f["v"]
                if len(p) > 1 and k == "see" and f["o"] == p[0] and policy_path(t, f["a"]) == p[1:] and not D(f["o"], f["a"], i):
                    v = fv(p[1:])
                    if v != INIT:
                        return v
            return INIT
        return fv(tuple(path))
    def val(path):
        path = tuple(path)
        if len(path) == 1:
            return flatval(path, c.n)
        xs = [i for i, f in c.sees if f["o"] == path[0] and f["a"] == path[1] and not D(path[0], path[1], i)]
        if not xs:
            return INIT
        return flatval(path[1:], xs[-1])
    return val

def partial_nest(c, gate="exact", m=1):
    """只嵌套前 m 层（m 次比先后）：第 m 层以下所有层都读第 m 层那一句的时刻（冻结，不再逐层截时间）。m=1 即 trunc_flat。"""
    D = gate_fn(c.ev, gate)
    t, ev, n = c.t, c.ev, c.n
    @lru_cache(maxsize=None)
    def val(path, upto, L):
        for i in range(upto - 1, -1, -1):
            k, f = ev[i]
            if len(path) == 1 and k == "tell" and f["h"] == path[0]:
                if D(f["h"], f["s"], i):
                    continue
                return f["v"]
            if len(path) > 1 and k == "see" and f["o"] == path[0] and policy_path(t, f["a"]) == path[1:]:
                if D(f["o"], f["a"], i):
                    continue
                nu = i if L < m else upto     # 前 m 层：截到这一句；更深：沿用冻结的时刻
                v = val(path[1:], nu, L + 1)
                if v != INIT:
                    return v
        return INIT
    return lambda p: val(tuple(p), n, 0)
