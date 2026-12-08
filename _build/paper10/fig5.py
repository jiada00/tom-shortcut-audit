"""Figure 5: below-chance forest plot. Data: _build/gapa/a5/a5_stats.py (rerun, checked against a5_stats.out); filled = Holm over the 40 family-B tests."""
import numpy as np
import pandas as pd
from scipy import stats
import _c as C
import a5ns

ns, _ = a5ns.load()
R, BASE, cells, item_acc, CONDS = ns["R"], ns["BASE"], ns["cells"], ns["item_acc"], ns["CONDS"][:5]
rows = []
for c in CONDS:
    for key in sorted(BASE):
        acc = np.array([item_acc(c, it) for it in cells(key)])
        for j, bn in enumerate(("chance", "lit_uni", "lit_freq")):
            d = acc - BASE[key][:, j]
            m, se = d.mean(), d.std(ddof=1) / np.sqrt(len(d))
            h = stats.t.ppf(.975, len(d) - 1) * se
            r = R[(R.cond == c) & (R.cell == key) & (R.base == bn)].iloc[0]
            assert abs(r["diff"] - m) < 1e-12
            rows.append(dict(cond=c, cell=key, base=bn, diff=m, lo=m - h, hi=m + h, holm_B=r.holm_B))
D = pd.DataFrame(rows)
C.style()
import matplotlib.pyplot as plt
keys = sorted(BASE)
assert len(keys) * len(CONDS) == 40
fig, axes = plt.subplots(1, 2, figsize=(8.5, 7.6), sharey=True)
for ax, bn, title in zip(axes, ("chance", "lit_freq"), ("baseline: uniform chance", "baseline: literal story options (count-weighted)")):
    y = 0; ticks, labels = [], []
    for key in keys:
        for i, c in enumerate(CONDS):
            r = D[(D.cond == c) & (D.cell == key) & (D.base == bn)].iloc[0]
            col = C.SERIES[i]
            ax.plot([r.lo, r.hi], [y, y], color=col, lw=1.8, solid_capstyle="round")
            ax.plot(r["diff"], y, "o", ms=5, mfc=col if r.holm_B < .05 else "white", mec=col, mew=1.4, zorder=3)
            y -= 1
        ticks.append(y + len(CONDS) / 2 + .5); labels.append(key); y -= 1.2
    ax.axvline(0, color=C.INK2, lw=1)
    ax.set_title(title, fontsize=9)
    ax.set_xlabel("accuracy minus baseline (95% CI, uncorrected)")
    ax.grid(axis="x", color=C.GRID, lw=.6); ax.set_axisbelow(True)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
axes[0].set_yticks(ticks); axes[0].set_yticklabels(labels)
hs = [plt.Line2D([], [], color=C.SERIES[i], marker="o", lw=1.8, label=c) for i, c in enumerate(CONDS)]
hs += [plt.Line2D([], [], ls="", marker="o", mfc=C.INK2, mec=C.INK2, label="significant (Holm, 40 tests)"),
       plt.Line2D([], [], ls="", marker="o", mfc="white", mec=C.INK2, label="not significant")]
fig.legend(handles=hs, loc="lower center", ncol=4, frameon=False)
fig.tight_layout(rect=(0, .07, 1, 1))
C.save(fig, "fig5")
for bn in ("chance", "lit_freq"):
    print(bn, int((D[D.base == bn].holm_B < .05).sum()), "/40 holm_B<.05")
