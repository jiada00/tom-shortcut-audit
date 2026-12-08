"""Figure 3: detection vs share p of genuinely reasoned items, per cell and slip delta. Data: _build/gapa/a3/out/a3.json (kind P, 'contains TRUE')."""
import json, re
import _c as C
import common as P

A3 = json.load(open(P.GAPA / "a3/out/a3.json"))
reps = A3["reps"]
Pk = [r for r in A3["results"] if r["kind"] == "P"]
keys = list(dict.fromkeys(r["key"] for r in Pk))
deltas = sorted({r["par"]["delta"] for r in Pk})
ps = sorted({r["par"]["p"] for r in Pk})
val = {(r["key"], r["par"]["delta"], r["par"]["p"]): r["cnt"].get("含TRUE", 0) / reps for r in Pk}
assert len(keys) == 12 and len(deltas) == 5 and len(ps) == 7
md = (P.GAPA / "a3/out/a3.md").read_text()
for key in keys:
    for d in deltas:
        m = re.search(rf"^{re.escape(key)} \| \S+ \| {d} \| (.*?) \| [^|]+$", md, re.M)
        assert [x.strip() for x in m.group(1).split("|")] == [f"{val[(key, d, p)]:.2f}" for p in ps]
C.style()
import matplotlib.pyplot as plt
SEQ = ["#c6dbef", "#8fbfe0", "#4c92c8", "#1f6fa8", "#08306b"]
fig, axes = plt.subplots(3, 4, figsize=(9, 6.6), sharex=True, sharey=True)
for ax, key in zip(axes.flat, keys):
    for d, col in zip(deltas, SEQ):
        ax.plot(ps, [val[(key, d, p)] for p in ps], color=col, lw=1.8, marker="o", ms=3, label=f"δ = {d}")
    ax.axhline(.8, color=C.INK2, lw=1, ls="--")
    ax.set_title(key, fontsize=9); ax.set_ylim(-.02, 1.04)
    ax.grid(color=C.GRID, lw=.6); ax.set_axisbelow(True)
    for s in ("top", "right"): ax.spines[s].set_visible(False)
for ax in axes[-1]: ax.set_xlabel("share p of genuinely reasoned items", fontsize=8)
for ax in axes[:, 0]: ax.set_ylabel("verdicts containing\ngenuine reasoning", fontsize=8)
h, l = axes[0, 0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=5, frameon=False)
fig.tight_layout(rect=(0, .05, 1, 1))
C.save(fig, "fig3")
