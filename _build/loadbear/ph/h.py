"""评审② 共用计分（照 run_rules.py 口径）。规则只拿 Ctx（题面），不读 meta / gold。"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__))))
from run_rules import load, binom_sf, M_TESTS, ALPHA
from rules import Ctx, FAMILIES, score_item
import json
CELLS = ["next2", "next3", "next4", "why2", "why3", "why4"]
_cache = {}
def data(split):
    if split not in _cache:
        _cache[split] = load(split)
    return _cache[split]
def bvals(split):
    r = json.load(open(f"{_TA_ROOT}/_build/loadbear/out/{split}.rules.json"))
    return {c: r["F0-first"][c]["b"] for c in CELLS}
def judge(ps, b):
    acc = sum(ps) / len(ps)
    p = binom_sf(round(sum(ps)), len(ps), b)
    return acc, p, (acc - b >= .20 and p < ALPHA / M_TESTS)
def evaluate(name, fn, splits=("dev1", "val1"), quiet=False):
    out = {}
    for sp in splits:
        B = bvals(sp)
        row = {}
        for cell in CELLS:
            ps = []
            for r in data(sp):
                if f'{r["qtype"]}{r["k"]}' != cell: continue
                a, _ = score_item(fn, r["A"]); b, _ = score_item(fn, r["B"])
                ps.append(a * b)
            row[cell] = judge(ps, B[cell])
        out[sp] = row
    if not quiet:
        for sp, row in out.items():
            print(f"{name:28s} {sp:5s} " + " ".join(f"{c}:{a:.2f}{'*' if br else ''}" for c, (a, p, br) in row.items()))
    return out
def pairs_by_cell(split, cell):
    return [r for r in data(split) if f'{r["qtype"]}{r["k"]}' == cell]
