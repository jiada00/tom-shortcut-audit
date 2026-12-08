"""成对结构：A/B 只差一句指认，故一条「两版都输出同一个二选一集合」的规则成对分上限 .25。
找出 {v, w}（门开 / 门关两版的答案）而不决定哪个：门盲 + 静态门两种重放的并集；终端告诉倒数第 2/3。"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); import h
from rules import simulate, uniform
from lib import evaluator
from run_rules import binom_sf
print("p(succ=10|n=40,b=.037) =", binom_sf(10, 40, .037), " thr", .05/600)
def term2(c):
    term = [f["v"] for _, f in c.tells if f["h"] == c.Q[-1]]
    rev = []
    for v in term[::-1]:
        if v not in rev: rev.append(v)
    return rev[1:3]
def union(*gs):
    def f(c):
        if c.qtype != "next": return uniform(c.opts)
        s = {simulate(c.t, c.ev, g)(c.Q) for g in gs}
        return uniform(c.opts, list(s))
    return f
h.evaluate("U-term2", lambda c: uniform(c.opts, term2(c)) if c.qtype == "next" else uniform(c.opts))
for gs in (("none", "static"), ("none", "static_before"), ("noaccept", "static_before"), ("none", "noaccept")):
    h.evaluate("U-" + "+".join(gs), union(*gs))
