"""exp014 统计件：成对表、按家族同步重采样的 bootstrap 差值。judge.py 与功效模拟共用。"""
from __future__ import annotations
import random
from collections import defaultdict
from common import read_jsonl


def load(items_path, rows_path):
    items = {f"{i['shell']}|{i['pair_id']}|{i['version']}|{i['qkind']}": i for i in read_jsonl(items_path)}
    rows = {r["key"]: r for r in read_jsonl(rows_path)}
    return items, rows


def pair_table(items, rows, qkind="belief"):
    """每个 (shell,pair_id) 的 x、y 两版都答对才算该对答对。返回 list[dict(family,type,shell,pair,ok)]。"""
    d = defaultdict(dict)
    for k, r in rows.items():
        it = items[k]
        if it["qkind"] != qkind:
            continue
        d[(it["shell"], it["pair_id"])][it["version"]] = (r["correct"], it)
    out = []
    for (sh, pid), v in d.items():
        if "x" in v and "y" in v:
            it = v["x"][1]
            out.append(dict(family=it["family"], type=it["type"], shell=sh, pair=pid, ok=int(v["x"][0] and v["y"][0])))
    return out


def by_family(tab):
    f = defaultdict(list)
    for t in tab:
        f[t["family"]].append(t)
    return f


def boot_diff(tabs_a, tabs_b, B=2000, seed=0):
    """tabs_a / tabs_b：同一批 pair 在两个条件下的 pair_table（按 (shell,pair) 对齐）。
    按家族同步重采样，返回 (点估计, 下界, 上界)；差 = mean(a) - mean(b)。"""
    kb = {(t["shell"], t["pair"]): t["ok"] for t in tabs_b}
    fam = defaultdict(list)
    for t in tabs_a:
        k = (t["shell"], t["pair"])
        if k in kb:
            fam[t["family"]].append((t["ok"], kb[k]))
    fs = list(fam)
    n = sum(len(v) for v in fam.values())
    pt = sum(a - b for v in fam.values() for a, b in v) / n
    rng = random.Random(seed)
    ds = []
    for _ in range(B):
        s = [fam[rng.choice(fs)] for _ in fs]
        m = sum(len(v) for v in s)
        ds.append(sum(a - b for v in s for a, b in v) / m)
    ds.sort()
    return pt, ds[int(0.025 * B)], ds[int(0.975 * B) - 1]
