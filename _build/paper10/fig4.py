"""Figure 4: lk accuracy by k, split by zero-level answer = / != correct; slope beta_k from a5_stats output (section 3b). Data: _build/gapa/a5/a5_stats.py (rerun, checked against a5_stats.out)."""
import re
import numpy as np
import pandas as pd
from scipy import stats
import _c as C
import a5ns

ns, text = a5ns.load()
L, CONDS = ns["L"], ns["CONDS"][:5]
slope = {}
for line in text.splitlines():
    m = re.match(r"^(\S+) \| (\d+) ([+-][0-9.]+) \[.*?\] ([0-9.e-]+) \|", line)
    if m and m.group(1) in CONDS:
        slope[m.group(1)] = (float(m.group(3)), m.group(4))
assert len(slope) == 5
g = L[L.cond.isin(CONDS)].groupby(["cond", "coinc", "k", "item"]).y.mean().reset_index()
agg = []
for (c, co, k), s in g.groupby(["cond", "coinc", "k"]):
    v = s.y.values
    agg.append((c, co, k, v.mean(), stats.t.ppf(.975, len(v) - 1) * v.std(ddof=1) / np.sqrt(len(v))))
A = pd.DataFrame(agg, columns=["cond", "coinc", "k", "acc", "ci"])
C.style()
import matplotlib.pyplot as plt
fig, axes = plt.subplots(1, 5, figsize=(10, 3.2), sharey=True)
for ax, c in zip(axes, CONDS):
    for co, col, lab in ((1, C.BLUE, "zero-level answer = correct"), (0, C.ORANGE, "zero-level answer ≠ correct")):
        s = A[(A.cond == c) & (A.coinc == co)].sort_values("k")
        ax.errorbar(s.k, s.acc, yerr=s.ci, color=col, lw=1.8, marker="o", ms=4.5, capsize=2, label=lab)
    b, p = slope[c]
    ax.set_title(f"{c}\nβ = {b:+.2f}\np = {p}", fontsize=8)
    ax.set_xticks([1, 2, 3, 4]); ax.set_xlabel("k"); ax.set_ylim(-.02, 1.02)
    ax.grid(axis="y", color=C.GRID, lw=.6); ax.set_axisbelow(True)
    for sp in ("top", "right"): ax.spines[sp].set_visible(False)
axes[0].set_ylabel("item-level accuracy")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=2, frameon=False)
fig.tight_layout(rect=(0, .09, 1, 1))
C.save(fig, "fig4")
print(A.round(3).to_string())
print(slope)
