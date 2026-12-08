"""评审② 汇总：各新规则在 k≥3 四格的 dev1 / val1 成对准确率、二项 p、是否击穿（run_rules 口径）。"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); import h
from lib import evaluator, partial_nest
from rules import Ctx
import importlib.util
spec = importlib.util.spec_from_file_location("pg", __import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'r_pairgate.py'))
def k_of(c): return len(c.Q) if c.qtype == "next" else max(len(p) for p in c.opath.values())
R = {
 "PH-spk-full (k层嵌套, 静态说话人门)": lambda c: c.solve(evaluator(c, gate="spk_static_before")),
 "PH-cut1-spk (1刀, 不递归)": lambda c: c.solve(partial_nest(c, "spk_static_before", 1)),
 "PH-cutk-2-spk (k-2刀, 不递归)": lambda c: c.solve(partial_nest(c, "spk_static_before", k_of(c) - 2)),
 "PH-cutk-2-exact (k-2刀, 递归)": lambda c: c.solve(partial_nest(c, "exact", k_of(c) - 2)),
}
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    pg = importlib.util.module_from_spec(spec); spec.loader.exec_module(pg)
R["N-pairgate-spk (0刀, 不递归)"] = pg.mk("spk_static_before")
R["N-pairgate-exact (0刀, 递归)"] = pg.mk("exact")
for name, fn in R.items():
    out = h.evaluate(name, fn, quiet=True)
    for sp in ("dev1", "val1"):
        print(f"{name:34s} {sp} " + "  ".join(f"{c} {a:.2f} p={p:.1e}{' 击穿' if br else ''}" for c, (a, p, br) in out[sp].items() if c[-1] in "34"))
