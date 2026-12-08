"""Figure 2: single-strategy recovery, idealized vs measured noise. Data: _build/fprint/set/recover.json (ideal, key 'strategy@0.25') and _build/gapa/a3/out/a3.json (measured, kind S)."""
import json, re
import numpy as np
import _c as C
import common as P

REC = json.load(open(P.MAIN / "_build/fprint/set/recover.json"))
A3 = json.load(open(P.GAPA / "a3/out/a3.json"))
reps = A3["reps"]
meas = {(r["key"], r["par"]["s"]): r["cnt"].get("hit", 0) / reps for r in A3["results"] if r["kind"] == "S"}
rows = [(k, s, c["single"][f"{s}@0.25"], meas[(k, s)]) for k, c in REC.items() for s in c["strategies"]]
assert len(rows) == len(meas)
keys = list(dict.fromkeys(r[0] for r in rows))
md = (P.GAPA / "a3/out/a3.md").read_text()
for key in keys:  # same cross-check as _build/paper1/fig2_recovery.py
    m = re.search(rf"^{re.escape(key)} \| (\d+) \| ([0-9.]+) \| .*? \| (\d+) \| ", md, re.M)
    v = np.array([r[3] for r in rows if r[0] == key])
    assert m and f"{np.median(v):.2f}" == m.group(2) and int(m.group(3)) == int((v >= .8).sum()), key
C.style()
import matplotlib.pyplot as plt
rng = np.random.default_rng(0)
fig, ax = plt.subplots(figsize=(9, 3.8))
for i, key in enumerate(keys):
    for j, (col, lab) in enumerate(((C.BLUE, "idealized noise (ε = .25, δ = .1)"), (C.ORANGE, "measured noise (post hoc, per cell)"))):
        v = np.array([r[2 + j] for r in rows if r[0] == key])
        x = i + (j - .5) * .36
        ax.plot(x + rng.uniform(-.1, .1, len(v)), v, "o", ms=4.5, mfc=col, mec="white", mew=.6, alpha=.9, label=lab if i == 0 else None, zorder=3)
        ax.plot([x - .15, x + .15], [np.median(v)] * 2, color="black", lw=2, zorder=4)
ax.axhline(.8, color=C.INK2, lw=1, ls="--")
ax.text(len(keys) - .5, .81, "gate .80", ha="right", va="bottom", fontsize=8, color=C.INK2)
ax.set_xticks(range(len(keys))); ax.set_xticklabels(keys, rotation=30, ha="right")
ax.set_ylim(-.02, 1.05); ax.set_ylabel("recovery rate")
ax.grid(axis="y", color=C.GRID, lw=.8); ax.set_axisbelow(True)
for s in ("top", "right"): ax.spines[s].set_visible(False)
ax.legend(loc="lower left", frameon=True, framealpha=.9, edgecolor="none")
fig.tight_layout()
C.save(fig, "fig2")
print("ideal worst per cell:", {k: round(min(r[2] for r in rows if r[0] == k), 2) for k in keys})
print("ideal min/max:", min(r[2] for r in rows), max(r[2] for r in rows))
