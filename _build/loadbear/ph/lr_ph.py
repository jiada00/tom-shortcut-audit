"""评审② 学习型：逐选项 LR（照 lr.py：next / why 各一模型，k 作特征，题内取最高，dev 内 GroupKFold(5) + dev→val）。
特征一律不用 exact 门。
  L-ph-shallow ：只做部分层（PN-m，m ≤ k−2 次截时间）+ 终端告诉的名次 + 计数；门 = none / static / static_before / noaccept。
  L-ph-shallow-spk：同上，门再加 spk_static_before（不递归的静态说话人门）。
  L-ph-noacc-plus：lr.struct_feats(gate=noaccept)（= L-struct-noacc）+ 全嵌套 spk_static_before 判定 + PN 特征。"""
import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__))); import h
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from lr import struct_feats, pair_scores
from lib import partial_nest, evaluator
from rules import Ctx

def term_rank(c, o):
    if c.qtype != "next":
        return {}
    term = [f["v"] for _, f in c.tells if f["h"] == c.Q[-1]]
    rev = []
    for v in term[::-1]:
        if v not in rev: rev.append(v)
    r = rev.index(o) if o in rev else 9
    return {f"trank{min(r,5)}": 1.0, "n_tell_o": sum(1 for _, f in c.tells if f["v"] == o)}

def shallow(c, o, gates):
    f = {}
    k = len(c.Q) if c.qtype == "next" else max(len(p) for p in c.opath.values())
    f["k"] = k
    p = c.Q if c.qtype == "next" else c.opath[o]
    tgt = o if c.qtype == "next" else c.P
    for g in gates:
        for m in (0, 1, 2):
            if m > k - 2:   # 只做部分层：截时间次数 ≤ k−2（完整需要 k−1）
                continue
            v = partial_nest(c, g, m)
            f[f"pn{m}_{g}"] = float(v(p) == tgt)
    f.update(term_rank(c, o))
    if c.qtype == "why":
        f["len"] = len(p); f["is_self"] = float(len(p) == 1)
        hd = p[1] if len(p) > 1 else None
        accX = [x for _, x in c.accs if x["h"] == c.X]
        f["named_to_X"] = sum(x["z"] == hd for x in accX)
        f["spoke_to_X"] = sum(x["s"] == hd for x in accX)
        f["n_xsee"] = sum(1 for _, x in c.sees if x["o"] == c.X and x["a"] == hd)
    return f

def feats(kind, c, o):
    if kind == "shallow":
        return shallow(c, o, ("none", "static", "static_before", "noaccept"))
    if kind == "shallow-spk":
        return shallow(c, o, ("none", "static", "static_before", "noaccept", "spk_static_before"))
    if kind == "noacc-plus":
        f = struct_feats(c, o, gate="noaccept")
        p = c.Q if c.qtype == "next" else c.opath[o]
        tgt = o if c.qtype == "next" else c.P
        f["full_spk"] = float(evaluator(c, gate="spk_static_before")(p) == tgt)
        f.update(shallow(c, o, ("noaccept", "spk_static_before")))
        return f
    raise ValueError(kind)

def build(pairs, qtype, kind):
    rows, y, grp, item = [], [], [], []
    for pi, r in enumerate(pairs):
        if r["qtype"] != qtype: continue
        for tag in "AB":
            it = r[tag]; c = Ctx(it)
            for o in it["options"]:
                rows.append(feats(kind, c, o)); y.append(int(o == it["gold"])); grp.append(pi)
                item.append((pi, tag, f'{r["qtype"]}{r["k"]}'))
    return rows, np.array(y), np.array(grp), item

def mat(rows, keys):
    return np.array([[r.get(k, 0.0) for k in keys] for r in rows])

def run(kind):
    dev, val = h.data("dev1"), h.data("val1")
    res = {}
    for q in ("next", "why"):
        rows, y, grp, item = build(dev, q, kind)
        keys = sorted({k for r in rows for k in r})
        X = mat(rows, keys)
        sc = np.zeros(len(y))
        for tr, te in GroupKFold(5).split(X, y, grp):
            sc[te] = LogisticRegression(C=1.0, max_iter=3000).fit(X[tr], y[tr]).decision_function(X[te])
        for cell, ps in pair_scores(sc, y, item).items(): res.setdefault(cell, {})["dev-cv"] = ps
        rows2, y2, _, item2 = build(val, q, kind)
        clf = LogisticRegression(C=1.0, max_iter=3000).fit(X, y)
        sc2 = clf.decision_function(mat(rows2, keys))
        for cell, ps in pair_scores(sc2, y2, item2).items(): res.setdefault(cell, {})["dev→val"] = ps
        top = sorted(zip(clf.coef_[0], keys), key=lambda t: -abs(t[0]))[:6]
        print(kind, q, "top coef:", ", ".join(f"{k}={w:+.2f}" for w, k in top))
    for ev, sp in (("dev-cv", "dev1"), ("dev→val", "val1")):
        B = h.bvals(sp)
        print(f"{'L-ph-'+kind:22s} {ev:7s} " + " ".join(
            f"{c}:{h.judge(res[c][ev], B[c])[0]:.2f}{'*' if h.judge(res[c][ev], B[c])[2] else ''}" for c in h.CELLS))

for kind in sys.argv[1:] or ("shallow", "shallow-spk", "noacc-plus"):
    run(kind)
