"""Shared helpers for the paper10 figure scripts (English text, PDF output). Reuses data loaders in ../paper1 (read-only)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = HERE.parents[1]
sys.path.insert(0, str(WT / "_build/paper1"))
sys.dont_write_bytecode = True
FIGS = WT / "docs/research/024_arxiv/figs"
PNG = WT / "_tmp/paper10figs"
FIGS.mkdir(parents=True, exist_ok=True)
PNG.mkdir(parents=True, exist_ok=True)

# colour-blind-safe (Okabe-Ito)
BLUE, ORANGE, GREEN, YELLOW, SKY, VERM, PURPLE = "#0072B2", "#E69F00", "#009E73", "#F0E442", "#56B4E9", "#D55E00", "#CC79A7"
SERIES = [BLUE, ORANGE, GREEN, VERM, PURPLE]
INK, INK2, GRID = "#111111", "#555555", "#e3e3e3"


def style():
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams.update({"font.family": "sans-serif", "font.size": 9, "axes.titlesize": 10,
                                "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8,
                                "legend.fontsize": 8, "pdf.fonttype": 42, "axes.unicode_minus": False})


def save(fig, name):
    fig.savefig(FIGS / f"{name}.pdf", facecolor="white")
    fig.savefig(PNG / f"{name}.png", dpi=130, facecolor="white")
