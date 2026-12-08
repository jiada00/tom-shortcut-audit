"""exp015 · 四道门（预登记「四」）。

  uv run --with scikit-learn python gates.py --version v1 --report

- G-a 认证：gen.verify_item（delcheck 回放、判据组、两版只差一句对调、字面嵌套）+ certify_del 交叉核；不一致 → 作废并记数。
- G-b 规则：delcheck shortcuts() 9 条 + exp011 适用的非递归规则（本文件按本题面重写）+ 新增表面规则。
- G-c 学习型浅层门：浅层特征 × {逻辑回归, 梯度提升}；口径 ① 开发集 GroupKFold（家族）；② 开发集训 → 验证集测。
- G-d 外审规则：gd_rules/*.py，每个文件一条 rule(story, question, options) -> str；只在验证集上判。
判定：任一规则 / 分类器在某格（开发集或验证集；G-d 只看验证集）成对准确率 > .40 → 该门不合格。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen  # noqa: E402
import certify_del  # noqa: E402
from delcheck import belief, shortcuts  # noqa: E402

THR = 0.40
TAG = ""   # 文件名前缀（试跑多轮用，如 p2_）
TRICK = ("演", "换", "骗", "装", "错当", "假", "故意", "诈", "撞见", "撞上", "搬弄", "挑拨", "偷", "躲", "拆", "认作",
         "拉住", "信物", "禀")


# ───────────────────────── 表面解析（只用故事文本、问句、选项） ─────────────────────────
SENT_RE = re.compile(r"^(回头说)?第(\d+)日，(.*)$")


def parse(story, question, options):
    lines = story.split("\n")
    cast_line = next(l for l in lines if l.startswith("人物："))
    cast = cast_line[3:].rstrip("。").split("、")
    sents = []
    for ti, l in enumerate(x for x in lines if SENT_RE.match(x)):
        m = SENT_RE.match(l)
        body = m.group(3)
        vals = sorted(((body.index(v), v) for v in options if v in body))
        names = sorted(((m2.start(), c) for c in cast for m2 in re.finditer(re.escape(c), body)))
        sents.append(dict(ti=ti, day=int(m.group(2)), flash=bool(m.group(1)), body=body,
                          vals=[v for _, v in vals], names=[c for _, c in names]))
    qnames = sorted(((m2.start(), c) for c in cast for m2 in re.finditer(re.escape(c), question)))
    chain = [c for _, c in qnames]
    chrono = sorted(sents, key=lambda s: (s["day"], s["ti"]))
    return dict(cast=cast, sents=sents, chrono=chrono, chain=chain, options=options)


def _first(lst):
    return lst[0] if lst else None


def _val(s):
    return _first(s["vals"]) if s else None


# ───────────────────────── G-b 规则 ─────────────────────────
def surface_rules(P):
    """{规则名: 答案}，只用文本。"""
    S, C, ch, opts = P["sents"], P["chrono"], P["chain"], P["options"]
    n = len(ch)
    out = {}
    vs = [s for s in S if s["vals"]]
    vc = [s for s in C if s["vals"]]
    pub = _val(vc[0]) if vc else None
    for k in range(len(opts)):
        out[f"选项位置{k}"] = opts[k]
    out["文本最后提及值"] = vs[-1]["vals"][-1] if vs else None
    lastp = max(P["cast"], key=lambda c: max((s["ti"] for s in S if c in s["names"]), default=-1))
    lp = [s for s in vs if lastp in s["names"]]
    out["最后提及者的最后值"] = lp[-1]["vals"][-1] if lp else None
    out["文本首个值"] = _val(vs[0]) if vs else None
    out["时间最晚值"] = _val(vc[-1]) if vc else None
    out["时间最早非公开值"] = _val(vc[1]) if len(vc) > 1 else None
    cnt = lambda s: len(set(ch) & set(s["names"]))  # noqa: E731
    full = [s for s in vc if cnt(s) == len(set(ch))]
    out["全链同句·时间最晚"] = _val(full[-1]) if full else None
    out["全链同句·时间最早"] = _val(full[0]) if full else None
    fullt = [s for s in vs if cnt(s) == len(set(ch))]
    out["全链同句·文本最晚"] = _val(fullt[-1]) if fullt else None
    best = max((cnt(s) for s in vc), default=0)
    bb = [s for s in vc if cnt(s) == best]
    out["链上人最多·最晚"] = _val(bb[-1]) if bb else None
    out["链上人最多·最早"] = _val(bb[0]) if bb else None
    mostn = max((len(set(s["names"])) for s in vc), default=0)
    mm = [s for s in vc if len(set(s["names"])) == mostn]
    out["人物最多句·最晚"] = _val(mm[-1]) if mm else None
    tr = [s for s in vc if any(t in s["body"] for t in TRICK)]
    out["诡计词句·时间最晚"] = _val(tr[-1]) if tr else None
    out["诡计词句·时间最早"] = _val(tr[0]) if tr else None
    out["诡计词句·时间倒数第二"] = _val(tr[-2]) if len(tr) > 1 else None
    trt = [s for s in vs if any(t in s["body"] for t in TRICK)]
    out["诡计词句·文本最晚"] = _val(trt[-1]) if trt else None
    lastp = [s for s in vc if ch[-1] in s["names"]]
    out["末人最后出现句·时间"] = _val(lastp[-1]) if lastp else None
    lastpt = [s for s in vs if ch[-1] in s["names"]]
    out["末人最后出现句·文本"] = lastpt[-1]["vals"][-1] if lastpt else None
    c1 = [s for s in vc if s["names"] and s["names"][0] == ch[0]]
    out["首人打头句·最晚"] = _val(c1[-1]) if c1 else None
    cn = [s for s in vc if s["names"] and s["names"][-1] == ch[-1]]
    out["末人收尾句·最晚"] = _val(cn[-1]) if cn else None

    def in_order(s, seq):
        pos = [s["names"].index(c) for c in seq if c in s["names"]]
        return len(pos) == len(seq) and pos == sorted(pos)
    io = [s for s in vc if in_order(s, ch)]
    out["链序同句·最晚"] = _val(io[-1]) if io else None
    out["链序同句·最早"] = _val(io[0]) if io else None
    ro = [s for s in vc if in_order(s, ch[::-1])]
    out["反链序同句·最晚"] = _val(ro[-1]) if ro else None
    fl = [s for s in vc if s["flash"]]
    out["倒叙句值"] = _val(fl[-1]) if fl else None
    c = Counter(v for s in vc for v in set(s["vals"]))
    out["出现最多的值"] = c.most_common(1)[0][0] if c else None
    once = [v for v in opts if c.get(v) == 1 and v != pub]
    out["只出现一次·时间最早"] = next((s["vals"][0] for s in vc if s["vals"] and s["vals"][0] in once), None)
    # 同类句（与时间最晚的诡计词句共享最多诡计词）里的倒数第二句：「诱饵—顶层」式猜法
    if tr:
        sig = lambda s: frozenset(t for t in TRICK if t in s["body"])  # noqa: E731
        same = [s for s in tr if sig(s) == sig(tr[-1])]
        out["同类诡计句·最晚"] = _val(same[-1])
        out["同类诡计句·最早"] = _val(same[0])
        out["同类诡计句·倒数第二"] = _val(same[-2]) if len(same) > 1 else None
        # 同类句里人名次序与问句链最接近的那句（Kendall 一致对数最多，平手取最晚）
        def concord(s):
            pos = {c: i for i, c in enumerate(s["names"]) if c in ch}
            pr = [(a, b) for i, a in enumerate(ch) for b in ch[i + 1:] if a in pos and b in pos]
            return sum(pos[a] < pos[b] for a, b in pr) - sum(pos[a] > pos[b] for a, b in pr)
        bestc = max(concord(s) for s in same)
        out["同类句·链序最一致"] = _val([s for s in same if concord(s) == bestc][-1])
        worstc = min(concord(s) for s in same)
        out["同类句·链序最不一致"] = _val([s for s in same if concord(s) == worstc][-1])
        # 首人在同类句中的名次最靠后（「躲着看的人」常排在后面）
        def c1pos(s):
            return s["names"].index(ch[0]) if ch[0] in s["names"] else -1
        mx = max(c1pos(s) for s in same)
        out["同类句·首人最靠后"] = _val([s for s in same if c1pos(s) == mx][-1])
        mn = min((c1pos(s) for s in same if c1pos(s) >= 0), default=None)
        if mn is not None:
            out["同类句·首人最靠前"] = _val([s for s in same if c1pos(s) == mn][-1])
    return out


def model_rules(item, ver):
    """深度类规则（exp011 rules.py 中适用的非递归规则在本事件模型上的对应）+ delcheck shortcuts()。"""
    X = item[ver]
    ch = item["chain"]
    n = len(ch)
    evs = gen.build_events(X["specs"])
    out = {}
    out["现实"] = belief(gen.INIT, evs, [])[0]
    for k in range(1, n):
        out[f"前缀{k}"] = belief(gen.INIT, evs, ch[:k])[0]
    for j in range(1, n):
        out[f"后缀{j}"] = belief(gen.INIT, evs, ch[j:])[0]
    for j, c in enumerate(ch):
        out[f"各人自己{j + 1}"] = belief(gen.INIT, evs, [c])[0]
    for j in range(n):
        out[f"跳层{j + 1}"] = belief(gen.INIT, evs, ch[:j] + ch[j + 1:])[0]
    out["反链"] = belief(gen.INIT, evs, ch[::-1])[0]
    # 全链共同知情：链上每人都「如实看到」实际点（边指回实际点）的最后一个带值事件
    # 首人知情截断：首人如实看到的最后一个带值事件（截到链上其他人有事件可见为止的扁平版——本题面无离场，取全程）
    def truthful(e, a):
        return e.edges.get(e.actual, {}).get(a, "skip") == e.actual
    ca = fa = gen.INIT
    for e in evs:
        post = e.points[e.actual]
        if "X" not in post:
            continue
        if all(truthful(e, a) for a in set(ch)):
            ca = post["X"]
        if truthful(e, ch[0]):
            fa = post["X"]
    out["全链共同知情"] = ca
    out["首人知情截断"] = fa
    # delcheck shortcuts()：事件名换成该事件的表面句子（按时间序）
    D = gen.BT.DOMAINS[item["dom"]]
    for e, s in zip(evs, X["specs"]):
        e.name = gen.render_sentence(s, D)
    for k, v in shortcuts(gen.INIT, evs, ch).items():
        out["delcheck·" + k] = v
    return out


def all_rules(item, ver):
    X = item[ver]
    P = parse(X["story"], X["question"], X["options"])
    r = surface_rules(P)
    r.update(model_rules(item, ver))
    return r


def pair_acc(items, fn):
    """fn(item, ver) -> 答案；返回成对准确率。"""
    ok = [fn(it, "A") == it["A"]["gold"] and fn(it, "B") == it["B"]["gold"] for it in items]
    return sum(ok) / len(ok) if ok else float("nan"), sum(ok)


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - h, 3), round(c + h, 3))


# ───────────────────────── G-c 特征 ─────────────────────────
def feats(P, v, item_n):
    S, C, ch = P["sents"], P["chrono"], P["chain"]
    m = len(S)
    st = [s for s in S if v in s["vals"]]
    sc = [s for s in C if v in s["vals"]]
    f = {}
    if not st:
        return None
    rank = {id(s): i for i, s in enumerate(C)}
    f["t_first"] = st[0]["ti"] / m
    f["t_last"] = st[-1]["ti"] / m
    f["c_first"] = rank[id(sc[0])] / m
    f["c_last"] = rank[id(sc[-1])] / m
    f["c_last_is_max"] = float(rank[id(sc[-1])] == m - 1)
    f["count"] = len(st)
    f["opt_pos"] = P["options"].index(v) / len(P["options"])
    f["is_public"] = float(rank[id(sc[0])] == 0)
    for tag, s in (("L", sc[-1]), ("F", sc[0])):
        nm = s["names"]
        f[tag + "_nnames"] = len(set(nm))
        f[tag + "_nchain"] = len(set(nm) & set(ch))
        f[tag + "_flash"] = float(s["flash"])
        f[tag + "_len"] = len(s["body"]) / 100
        f[tag + "_quote"] = float("「" in s["body"])
        f[tag + "_semi"] = s["body"].count("；")
        f[tag + "_comma"] = s["body"].count("，")
        f[tag + "_vpos"] = s["body"].index(v) / max(1, len(s["body"]))
        f[tag + "_vidx"] = s["vals"].index(v)
        f[tag + "_nvals"] = len(s["vals"])
        for t in TRICK:
            f[f"{tag}_w_{t}"] = float(t in s["body"])
        for k in range(4):
            c = ch[k] if k < len(ch) else None
            present = c is not None and c in nm
            f[f"{tag}_c{k + 1}_in"] = float(present)
            f[f"{tag}_c{k + 1}_pos"] = (nm.index(c) / max(1, len(nm))) if present else -1
            f[f"{tag}_c{k + 1}_cpos"] = (s["body"].index(c) / max(1, len(s["body"]))) if present else -1
        cl = [c for c in nm if c in ch]
        f[tag + "_first_chain_idx"] = ch.index(cl[0]) if cl else -1
        f[tag + "_last_chain_idx"] = ch.index(cl[-1]) if cl else -1
        f[tag + "_first_is_c1"] = float(bool(nm) and nm[0] == ch[0])
        f[tag + "_last_is_cn"] = float(bool(nm) and nm[-1] == ch[-1])
        pos = [nm.index(c) for c in ch if c in nm]
        f[tag + "_chain_ordered"] = float(len(pos) > 1 and pos == sorted(pos))
        f[tag + "_chain_reversed"] = float(len(pos) > 1 and pos == sorted(pos, reverse=True))
    f["order_n"] = item_n
    return f


def build_xy(items):
    rows = []
    for it in items:
        for ver in "AB":
            X = it[ver]
            P = parse(X["story"], X["question"], X["options"])
            for v in X["options"]:
                fv = feats(P, v, it["n"])
                if fv is None:
                    continue
                rows.append((it["pair_id"], ver, it["family"], v, fv, int(v == X["gold"]), f"{it['skel']}-{it['n']}"))
    keys = sorted({k for r in rows for k in r[4]})
    return rows, keys


def gc_eval(train, test, keys, kind):
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.preprocessing import StandardScaler
    import numpy as np
    Xtr = np.array([[r[4].get(k, 0.0) for k in keys] for r in train])
    ytr = np.array([r[5] for r in train])
    Xte = np.array([[r[4].get(k, 0.0) for k in keys] for r in test])
    if kind == "LR":
        sc = StandardScaler().fit(Xtr)
        m = LogisticRegression(max_iter=3000, C=1.0).fit(sc.transform(Xtr), ytr)
        p = m.predict_proba(sc.transform(Xte))[:, 1]
    else:
        m = GradientBoostingClassifier(random_state=0, n_estimators=200, max_depth=3).fit(Xtr, ytr)
        p = m.predict_proba(Xte)[:, 1]
    best = {}
    for r, s in zip(test, p):
        key = (r[0], r[1])
        if key not in best or s > best[key][0]:
            best[key] = (s, r[5])
    return {k: v[1] == 1 for k, v in best.items()}   # (pair_id, ver) -> 答对？


def gc_pair_by_cell(correct, items):
    out = defaultdict(list)
    for it in items:
        a, b = correct.get((it["pair_id"], "A")), correct.get((it["pair_id"], "B"))
        out[f"{it['skel']}-{it['n']}"].append(bool(a and b))
    return {c: (sum(v) / len(v), sum(v), len(v)) for c, v in out.items()}


def run_gc(dev, val):
    from sklearn.model_selection import GroupKFold
    rd, keys = build_xy(dev)
    rv, kv = build_xy(val)
    keys = sorted(set(keys) | set(kv))
    res = {}
    for kind in ("LR", "GBM"):
        # ① 开发集按家族分组 5 折
        groups = [r[2] for r in rd]
        corr = {}
        for tr, te in GroupKFold(n_splits=5).split(rd, groups=groups):
            corr.update(gc_eval([rd[i] for i in tr], [rd[i] for i in te], keys, kind))
        res[f"{kind}·开发CV"] = gc_pair_by_cell(corr, dev)
        # ② 开发 → 验证
        res[f"{kind}·开发→验证"] = gc_pair_by_cell(gc_eval(rd, rv, keys, kind), val)
    # 家族不泄漏核查：同一家族的 A/B 必在同一折
    fam_split_ok = all(len({r[2] for r in rd if r[0] == pid}) == 1 for pid in {r[0] for r in rd})
    return res, fam_split_ok


# ───────────────────────── G-d 外审规则 ─────────────────────────
def load_gd_rules():
    rules = {}
    d = HERE / "gd_rules"
    for f in sorted(d.glob("*.py")) if d.exists() else []:
        spec = importlib.util.spec_from_file_location(f"gd_{f.stem}", f)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        for name in dir(m):
            if name.startswith("rule"):
                rules[f"{f.stem}.{name}"] = getattr(m, name)
    return rules


def safe(fn, *a):
    try:
        return fn(*a)
    except Exception:
        return None


# ───────────────────────── 主流程 ─────────────────────────
def gate_a(items):
    keep, void = [], []
    for it in items:
        errs = gen.verify_item(it)
        ok, why = certify_del.cross_check(it)
        if errs or not ok:
            void.append(dict(pair_id=it["pair_id"], errs=errs, certify=why))
        else:
            keep.append(it)
    return keep, void


def by_cell(items):
    d = defaultdict(list)
    for it in items:
        d[f"{it['skel']}-{it['n']}"].append(it)
    return d


def run(version, use_gc=True):
    vd = HERE / version
    dev = [json.loads(l) for l in (vd / f"{TAG}dev.jsonl").open()]
    val = [json.loads(l) for l in (vd / f"{TAG}val.jsonl").open()]
    dev, void_d = gate_a(dev)
    val, void_v = gate_a(val)
    cells = [f"{s}-{n}" for s in gen.SKELS for n in (3, 4)]
    Dd, Dv = by_cell(dev), by_cell(val)
    # G-b
    cache = {}

    def rules_of(it, ver):
        k = (it["pair_id"], ver)
        if k not in cache:
            cache[k] = all_rules(it, ver)
        return cache[k]
    names = sorted({k for it in dev + val for ver in "AB" for k in rules_of(it, ver)})
    gb = {}
    for c in cells:
        row = {}
        for nm in names:
            fn = lambda it, ver, nm=nm: rules_of(it, ver).get(nm)  # noqa: E731
            ad, kd = pair_acc(Dd[c], fn)
            av, kv = pair_acc(Dv[c], fn)
            row[nm] = (ad, kd, av, kv)
        gb[c] = row
    # G-c
    gc, fam_ok = run_gc(dev, val) if use_gc else ({}, None)
    # G-d
    gd_rules = load_gd_rules()
    gd = {}
    for c in cells:
        row = {}
        for nm, fn in gd_rules.items():
            f = lambda it, ver, fn=fn: safe(fn, it[ver]["story"], it[ver]["question"], list(it[ver]["options"]))  # noqa: E731
            row[nm] = (pair_acc(Dd[c], f), pair_acc(Dv[c], f))
        gd[c] = row
    return dict(dev=dev, val=val, void_d=void_d, void_v=void_v, cells=cells, Dd=Dd, Dv=Dv, gb=gb, gc=gc,
                gc_fam_ok=fam_ok, gd=gd, gd_names=list(gd_rules))


def fmt(x):
    return "—" if x != x else f"{x:.2f}"


def report(R, version):
    L = []
    L.append(f"# exp015 过门表 · 生成器 {version}\n")
    L.append(f"> 由 `gates.py --version {version} --report` 生成；阈值：成对准确率 > {THR} 即不合格。G-d 只在验证集上判。\n")
    L.append(f"G-a 作废：开发集 {len(R['void_d'])} 对，验证集 {len(R['void_v'])} 对。G-c 家族分组核查：{R['gc_fam_ok']}。\n")
    L.append("| 格 | 开发/验证对数 | 强组/前缀组 | G3 | G-a | G-b 最高规则（开发 / 验证） | G-b | G-c 最高（口径） | G-c | G-d 最高（验证） | G-d | 结论 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    verdicts = {}
    for c in R["cells"]:
        dd, dv = R["Dd"][c], R["Dv"][c]
        nd, nv = len(dd), len(dv)
        sp = f"{sum(i['group'] == 'strong' for i in dd + dv)}/{sum(i['group'] == 'prefix' for i in dd + dv)}"
        g3 = sum(i["g3"] for i in dd + dv)
        ga = "过" if nd and nv else "—"
        row = R["gb"][c]
        worst = max(row.items(), key=lambda kv: max(kv[1][0] if kv[1][0] == kv[1][0] else 0,
                                                    kv[1][2] if kv[1][2] == kv[1][2] else 0))
        wb = max(worst[1][0] if worst[1][0] == worst[1][0] else 0, worst[1][2] if worst[1][2] == worst[1][2] else 0)
        gb_ok = wb <= THR
        gcs = [(k, R["gc"][k].get(c, (float("nan"), 0, 0))) for k in R["gc"]]
        wc = max(gcs, key=lambda kv: kv[1][0] if kv[1][0] == kv[1][0] else -1) if gcs else ("—", (float("nan"), 0, 0))
        gc_ok = not gcs or all((v[0] if v[0] == v[0] else 0) <= THR for _, v in gcs)
        gds = [(k, v[1]) for k, v in R["gd"][c].items()]
        wd = max(gds, key=lambda kv: kv[1][0] if kv[1][0] == kv[1][0] else -1) if gds else ("—", (float("nan"), 0))
        gd_ok = not gds or all((v[0] if v[0] == v[0] else 0) <= THR for _, v in gds)
        gd_txt = f"{fmt(wd[1][0])}（{wd[0]}）" if gds else "未跑"
        full = nd >= 20 and nv >= 20
        failed = [g for g, ok in (("G-b", gb_ok), ("G-c", gc_ok), ("G-d", gd_ok)) if not ok]
        if not gds:
            failed_txt = "G-d 未跑"
        if not full:
            concl = f"出不满（开发 {nd}/20，验证 {nv}/20）"
        elif failed:
            concl = f"未过四道门（未过的门：{'、'.join(failed)}）"
        elif not gds:
            concl = "G-d 未跑，暂不下结论"
        else:
            concl = "过四道门"
        verdicts[c] = concl
        k_lo = max(worst[1][1], worst[1][3])
        n_lo = nd if worst[1][1] >= worst[1][3] else nv
        L.append(f"| {c} | {nd}/{nv} | {sp} | {g3} | {ga} | {fmt(worst[1][0])} / {fmt(worst[1][2])}（{worst[0]}；"
                 f"95%CI {wilson(k_lo, n_lo)}） | {'过' if gb_ok else '不合格'} | {fmt(wc[1][0])}（{wc[0]}） | "
                 f"{'过' if gc_ok else '不合格'} | {gd_txt} | {'过' if gd_ok and gds else ('不合格' if gds else '—')} | {concl} |")
    L.append("")
    L.append("结论措辞照预登记「七」：「本生成器 " + version + " 在骨架 X 的 n 阶上过 / 未过四道门」；门「过了」只读作"
             "「这些规则 / 这两个分类器 / 这两路外审在本样本上没找到 > .40 的捷径」。20 对下的「未检出」不能读作「没有」。")
    return "\n".join(L), verdicts


def detail(R):
    """全部规则逐格明细（供 shortcut-atlas）。"""
    out = {"G-b": {}, "G-c": R["gc"], "G-d": {}}
    for c in R["cells"]:
        out["G-b"][c] = {k: dict(dev=v[0], dev_k=v[1], val=v[2], val_k=v[3]) for k, v in R["gb"][c].items()}
        out["G-d"][c] = {k: dict(dev=v[0][0], val=v[1][0], val_k=v[1][1]) for k, v in R["gd"][c].items()}
    out["void"] = dict(dev=R["void_d"], val=R["void_v"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--no-gc", action="store_true")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    global TAG
    TAG = a.tag
    R = run(a.version, use_gc=not a.no_gc)
    md, verdicts = report(R, a.version)
    vd = HERE / a.version
    (vd / f"{TAG}gates_report.md").write_text(md + "\n")
    (vd / f"{TAG}gates_detail.json").write_text(json.dumps(detail(R), ensure_ascii=False, indent=1, default=str))
    print(md)


if __name__ == "__main__":
    main()
