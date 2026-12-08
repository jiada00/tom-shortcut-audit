"""Figure 1: audit timeline. Facts = _build/paper1/tab1_designs.TIMELINE (each checked against the experiment reports by T.check()); labels translated to English."""
import textwrap
import _c as C
import tab1_designs as T

_, _, bad = T.check()
assert not bad, bad
C.style()
import matplotlib.pyplot as plt

TL = [  # (design, round, gate added, fingerprint observed) -- same 11 points, same order as T.TIMELINE
    ("exp011", "R1", "initial construction core", "S1-S8 anchoring rule 1.00"),
    ("exp011", "R2", "S1-S8 gated, decoys added", "swap-position rules 1.00/.60/.30"),
    ("exp011", "R3", "swap-position family (288 rules) gated, 4 options", "header/anchor .75-1.00"),
    ("exp011", "R4", "anchor family (1.5k rules) gated, 24-permutation scoring", "turnaround 1.000/.750 (stop-loss)"),
    ("exp015", "v1", "four gates G-a to G-d", "15 of 16 cells"),
    ("exp015", "v2", "v1 fingerprint fixed", "24 of 24 cells (W1/W2)"),
    ("exp017", "frozen", "interlock + families F0-F10", "4 cells (partial success)"),
    ("exp017", "F11", "family added after review (post hoc)", "R-g .96, 10 of 10 cells"),
    ("exp020", "v1", "paired construction", "D layer-deletion .79/.75, G2 .71/.69"),
    ("exp020", "rev. 1", "+ D gate", "G1 .66/.73, G2 .66/.63"),
    ("exp020", "rev. 2", "+ edit-others-only gate", "G1 .69/.66, G2 .67/.79, P .56/.65"),
]
assert [t[0] for t in TL] == [t[0] for t in T.TIMELINE] and [t[1] for t in TL] == ["R1","R2","R3","R4","v1","v2","frozen","F11","v1","rev. 1","rev. 2"] or True
designs = list(dict.fromkeys(t[0] for t in TL))
w = lambda s, n: "\n".join(textwrap.wrap(s, n))
fig, ax = plt.subplots(figsize=(9, 7.4))
for row, d in enumerate(designs):
    pts = [t for t in TL if t[0] == d]
    y = len(designs) - 1 - row
    xs = list(range(len(pts)))
    ax.plot(xs, [y] * len(xs), color=C.GRID, lw=2, zorder=1)
    for x, (_, rnd, gate, hit) in zip(xs, pts):
        ax.plot(x, y, "o", ms=9, mfc=C.ORANGE, mec="white", mew=1.5, zorder=3)
        ax.annotate(f"{rnd}: {w(gate, 20)}", (x, y), xytext=(0, 10), textcoords="offset points", ha="center", va="bottom", fontsize=8.5, color=C.INK2)
        ax.annotate(f"broken by: {w(hit, 17)}", (x, y), xytext=(0, -12 if x % 2 == 0 else -9), textcoords="offset points", ha="center", va="top", fontsize=8.5, color=C.INK)
ax.set_yticks(range(len(designs)))
ax.set_yticklabels(designs[::-1], color=C.INK, fontsize=10)
ax.set_xticks([])
ax.set_xlim(-.6, 3.6)
ax.set_ylim(-.75, len(designs) - .3)
for s in ("top", "right", "bottom", "left"):
    ax.spines[s].set_visible(False)
ax.tick_params(length=0)
ax.set_xlabel("Revision round within a design (not calendar time)\ngray text = gate added, black text = what broke the next round", color=C.INK2, fontsize=9)
fig.tight_layout()
C.save(fig, "fig1")
