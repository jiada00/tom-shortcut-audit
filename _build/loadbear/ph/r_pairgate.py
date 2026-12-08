"""手写成对结构规则（next）：不嵌套。候选 = 链尾 Q[-1] 听到的倒数第 2 / 第 3 个不同地名（倒数第 1 个是事后漂移）。
决胜 = 问句链上任一相邻对 (h, x)（含链尾与告诉者）在「h 对 x 的某次看见 / x 对 h 的某次告诉」那一刻被门挡住 → 取较早的（门关）；否则取较晚的。
门 = spk_static_before（不递归）或 exact（含递归，对照）。只比「那一句」与指认句的先后，不逐层截时间。"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); import h
from lib import gate_fn
from rules import uniform
def mk(gate, skip_first=True):
    def f(c):
        if c.qtype != "next": return uniform(c.opts)
        D = gate_fn(c.ev, gate)
        term = [(i, x) for i, x in c.tells if x["h"] == c.Q[-1]]
        rev = []
        for i, x in term[::-1]:
            if x["v"] not in [r[1]["v"] for r in rev]: rev.append((i, x))
        if len(rev) < 3: return uniform(c.opts, [r[1]["v"] for r in rev])
        late, early = rev[1], rev[2]
        last_term = rev[0][0]
        blocked = False
        for a, b in zip(c.Q, c.Q[1:]):
            ss = [i for i, x in c.sees if x["o"] == a and x["a"] == b and i < last_term]
            for i in (ss[1:] if skip_first else ss):
                blocked |= D(a, b, i)
        blocked |= D(c.Q[-1], late[1]["s"], late[0])
        return uniform(c.opts, [early[1]["v"] if blocked else late[1]["v"]])
    return f
for g in ("spk_static_before", "exact", "noaccept"):
    for sf in (True, False):
        h.evaluate(f"N-pairgate-{g[:4]}-{'skip1' if sf else 'all'}", mk(g, sf))
