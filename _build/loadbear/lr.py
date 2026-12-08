"""exp019 · 学习型浅门（固定对抗族 L）：逐选项二分类 LR，题内取分数最高者。

L-nchar   邻字：选项（next = 地名；why = 链头人名）每次出现处左右各 4 字的字 1–2 元组（哈希 2^16 维）。
L-struct-noacc  同 L-struct，但凡用精确门的特征都换成不递归的门（进闸门，证伪看它）。
L-struct-plus   L-struct + AX-d1 / AX-top1 判定（事后族 PH，不进闸门）。
L-struct  结构：计数 / 名次特征 + 各「门消融求解器」（无门、静态门、先前存在门、无时间嵌套、浅一层、二阶实际去处）
          与支撑图的判定作为特征——即把 G / R 族学成一个组合。**不含** AX（近似求解器）与精确求解器。
评估两种：dev 内 GroupKFold(5)（按对分组）；dev 训练 → val 测。next / why 各训一个模型（k 作特征）。
用法：python lr.py [dev val]   → out/<dev>-<val>.lr.json + 打印表
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from sklearn.feature_extraction import FeatureHasher
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from scipy.sparse import hstack, csr_matrix

from rules import Ctx, simulate, _cands_support, INIT
from run_rules import load, binom_sf, M_TESTS, ALPHA

HERE = Path(__file__).resolve().parent


def key_of(c, o):
    if c.qtype == "next":
        return o
    p = c.opath[o]
    return p[1] if len(p) > 1 else c.X


def nchar_feats(c, o):
    s = c.it["story"]
    key = key_of(c, o)
    d = {}
    i = s.find(key)
    while i >= 0:
        win = s[max(0, i - 4):i] + "□" + s[i + len(key):i + len(key) + 4]
        for n in (1, 2):
            for j in range(len(win) - n + 1):
                g = win[j:j + n]
                d[g] = d.get(g, 0) + 1
        i = s.find(key, i + 1)
    return d


def struct_feats(c, o, gate="exact", plus=False):
    """gate="noaccept"：所有用到精确门的特征改用不递归的门（L-struct-noacc，评审① 2）。
    plus：再加 AX-d1 / AX-top1 判定（L-struct-plus，事后族 PH，评审① 9）。"""
    vals = {m: simulate(c.t, c.ev, m) for m in ("none", "static", "static_before")}
    flat = simulate(c.t, c.ev, gate, nest=False)
    ex = simulate(c.t, c.ev, gate)
    f = {"k": len(c.Q) if c.qtype == "next" else max(len(p) for p in c.opath.values())}
    sup_t = set(_cands_support(c, True))
    sup_n = set(_cands_support(c, False))
    f["sup_timed"] = o in sup_t
    f["sup_notime"] = o in sup_n
    f["n_sup_timed"] = len(sup_t)
    if c.qtype == "next":
        Q = c.Q
        f["n_tell"] = sum(1 for _, x in c.tells if x["v"] == o)
        tl = [i for i, x in c.tells if x["h"] == Q[-1] and x["v"] == o]
        f["n_tell_term"] = len(tl)
        f["last_tell_term_rank"] = (tl[-1] / c.n) if tl else -1
        f["first_tell_rank"] = next((i / c.n for i, x in c.tells if x["v"] == o), -1)
        for m, v in vals.items():
            f["is_" + m] = v(Q) == o
            f["is_" + m + "_lowX"] = v((c.X,)) == o
        f["is_flat"] = flat(Q) == o
        f["is_shallow"] = len(Q) > 2 and ex((c.X,) + Q[2:]) == o
        f["is_actual"] = ex(Q[1:]) == o
        f["is_self"] = ex((c.X,)) == o
    else:
        p = c.opath[o]
        f["len"] = len(p)
        f["is_self"] = len(p) == 1
        h = p[1] if len(p) > 1 else None
        xs = [i for i, x in c.sees if x["o"] == c.X and x["a"] == h]
        f["n_xsee"] = len(xs)
        f["last_xsee_rank"] = xs[-1] / c.n if xs else -1
        accX = [(i, x) for i, x in c.accs if x["h"] == c.X]
        f["n_accused_to_X"] = sum(1 for _, x in accX if x["z"] == h)
        f["n_spoke_to_X"] = sum(1 for _, x in accX if x["s"] == h)
        f["last_acc_names"] = bool(accX) and accX[-1][1]["z"] == h
        f["last_acc_speaker"] = bool(accX) and accX[-1][1]["s"] == h
        bef = [x for i, x in accX if xs and i < xs[-1]]
        f["lastbefore_names"] = bool(bef) and bef[-1]["z"] == h
        f["lastbefore_speaker"] = bool(bef) and bef[-1]["s"] == h
        f["any_acc_on_chain"] = sum(1 for _, x in c.accs if (x["h"], x["z"]) in set(zip(p, p[1:])))
        for m, v in vals.items():
            f["is_" + m] = v(p) == c.P
        f["is_flat"] = flat(p) == c.P
        f["is_shallow"] = ex(p[:-1] if len(p) > 1 else p) == c.P
        f["is_actual"] = len(p) > 1 and ex(p[1:]) == c.P
        f["n_tell_P_term"] = sum(1 for _, x in c.tells if x["h"] == p[-1] and x["v"] == c.P)
    # 同一句指认重复出现的次数（评审① 9）：与本选项键有关的指认的最大重复数
    key = key_of(c, o)
    from collections import Counter as _C
    rep = _C((x["s"], x["h"], x["z"]) for _, x in c.accs)
    f["max_rep_acc"] = max([n for (a, b, z), n in rep.items() if key in (a, b, z)] or [0])
    if plus:
        from rules import _top_scope
        d1 = simulate(c.t, c.ev, "depth1")
        t1 = simulate(c.t, c.ev, "exact", scope=_top_scope(c, 1))
        p = c.Q if c.qtype == "next" else c.opath[o]
        tgt = o if c.qtype == "next" else c.P
        f["is_d1"] = d1(p) == tgt
        f["is_top1"] = t1(p) == tgt
    return {a: float(b) for a, b in f.items()}


KINDS = {"nchar": None, "struct": dict(), "struct-noacc": dict(gate="noaccept"), "struct-plus": dict(plus=True)}


def build(pairs, qtype, kind):
    rows, y, grp, item = [], [], [], []
    for pi, r in enumerate(pairs):
        if r["qtype"] != qtype:
            continue
        for tag in ("A", "B"):
            it = r[tag]
            c = Ctx(it)
            for o in it["options"]:
                rows.append(nchar_feats(c, o) if kind == "nchar" else struct_feats(c, o, **KINDS[kind]))
                y.append(int(o == it["gold"]))
                grp.append(pi)
                item.append((pi, tag, f'{r["qtype"]}{r["k"]}'))
    return rows, np.array(y), np.array(grp), item


def vectorize(train_rows, test_rows, kind):
    if kind == "nchar":
        h = FeatureHasher(n_features=2 ** 16, input_type="dict")
        return h.transform(train_rows), h.transform(test_rows)
    keys = sorted({k for r in train_rows for k in r})
    def m(rows):
        return csr_matrix(np.array([[r.get(k, 0.0) for k in keys] for r in rows]))
    return m(train_rows), m(test_rows)


def pair_scores(scores, y, item):
    """题内取最高分（并列均分）→ 每题对的概率 → 成对分。返回 {cell: [pair_score]}。"""
    by = {}
    for s, yy, it in zip(scores, y, item):
        by.setdefault(it, []).append((s, yy))
    p_item = {}
    for it, lst in by.items():
        m = max(s for s, _ in lst)
        top = [yy for s, yy in lst if s >= m - 1e-12]
        p_item[it] = sum(top) / len(top)
    out = {}
    for (pi, tag, cell), p in p_item.items():
        if tag == "A":
            out.setdefault(cell, []).append(p * p_item[(pi, "B", cell)])
    return out


def fit_pred(Xtr, ytr, Xte):
    clf = LogisticRegression(C=1.0, max_iter=2000)
    clf.fit(Xtr, ytr)
    return clf.decision_function(Xte)


def run(kind, dev, val):
    res = {}
    for qtype in ("next", "why"):
        rows, y, grp, item = build(dev, qtype, kind)
        # dev 内 GroupKFold
        sc = np.zeros(len(y))
        for tr, te in GroupKFold(n_splits=5).split(rows, y, grp):
            Xtr, Xte = vectorize([rows[i] for i in tr], [rows[i] for i in te], kind)
            sc[te] = fit_pred(Xtr, y[tr], Xte)
        for cell, ps in pair_scores(sc, y, item).items():
            res.setdefault(cell, {})["dev-cv"] = ps
        # dev → val
        rows2, y2, _, item2 = build(val, qtype, kind)
        Xtr, Xte = vectorize(rows, rows2, kind)
        sc2 = fit_pred(Xtr, y, Xte)
        for cell, ps in pair_scores(sc2, y2, item2).items():
            res.setdefault(cell, {})["dev→val"] = ps
    return res


def main():
    import sys
    a, b = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else ("dev", "val")
    dev, val = load(a), load(b)
    rules_dev = json.load(open(HERE / "out" / f"{a}.rules.json"))
    rules_val = json.load(open(HERE / "out" / f"{b}.rules.json"))
    out, lines = {}, ["| 规则 | 评估 | " + " | ".join(c for c in sorted(rules_dev["F0-first"]) if not c.startswith("_")) + " | 击穿格 |"]
    lines.append("|---|---|" + "---|" * 7)
    for kind in KINDS:
        res = run(kind, dev, val)
        name = "L-" + kind
        out[name] = {}
        for ev, ref in (("dev-cv", rules_dev), ("dev→val", rules_val)):
            cells = sorted(c for c in ref["F0-first"] if not c.startswith("_"))
            row, nb = [], 0
            for cell in cells:
                ps = res[cell][ev]
                acc = sum(ps) / len(ps)
                bb = ref["F0-first"][cell]["b"]
                p = binom_sf(round(sum(ps)), len(ps), bb)
                broke = acc - bb >= .20 and p < ALPHA / M_TESTS
                nb += broke
                out[name].setdefault(ev, {})[cell] = dict(n=len(ps), acc=float(acc), b=bb, p=float(p), broke=bool(broke))
                row.append(f"{acc:.2f}" + ("**击穿**" if broke else ""))
            lines.append(f"| {name} | {ev} | " + " | ".join(row) + f" | {nb} |")
    json.dump(out, open(HERE / "out" / f"{a}-{b}.lr.json", "w"), ensure_ascii=False, indent=1)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
