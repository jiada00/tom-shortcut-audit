"""exp015 v2 · 四道门 + 回归集（readme 第四节冻结判据 + 第九节〔v2·回归集〕）。

  cd _build/narrgen2 && uv run --with scikit-learn python gates_v2.py --version v2 --report

- 复用 v1 `_build/narrgen/gates.py`（只读，importlib 载入；载入前把模块名 gen / certify_del 指到 gen_v2 / certify_del_v2）。
- G-a：gen_v2.verify_item（含 certify_del_v2 交叉核）+ textcheck_v2.check_item（文本→事件核）；任一不一致 → 作废并记数。
- G-b：v1 全部规则（surface_rules + model_rules，含 delcheck shortcuts）+ 本文件新增「引用跟随」表面规则。
- G-c：v1 浅层特征 + 引用特征 + 邻字特征（链上人名左右各 2 字，人名记 Ｎ、值记 Ｖ；顿号名单），LR / GBM，
  口径 ① 开发集 GroupKFold(家族) 5 折；② 开发 → 验证。
- G-d：本目录 gd_rules/*.py（v2 外审规则编码），只在验证集判。
- 回归：v1 全部 G-b 规则、v1 G-c 两分类器（v1 特征集，在 v2 开发集重训）、v1 子代理邻字 LR（ctx_clf 同法）、
  v1 gd_rules/{gpt,deepseek}.py 全部规则、v1 子代理 rules_hand.py 全部规则；任一在某格（开发或验证）> .40 → 「回归击穿」，
  计入该格未过门（门名「回归」）。
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
V1 = HERE.parent / "narrgen"
ADV = V1 / "review" / "adv_shortcut"
sys.path.insert(0, str(HERE))
import gen_v2  # noqa: E402
import certify_del_v2  # noqa: E402
import textcheck_v2  # noqa: E402

sys.modules["gen"] = gen_v2
sys.modules["certify_del"] = certify_del_v2


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


G1 = _load("gates_v1", V1 / "gates.py")
THR = G1.THR
pair_acc, wilson, fmt, safe = G1.pair_acc, G1.wilson, G1.fmt, G1.safe
TAG = ""

# v1 子代理规则（rules_hand 依赖同目录 lib）
sys.path.insert(0, str(ADV))
RH = _load("rules_hand_v1", ADV / "rules_hand.py")
LIB = sys.modules["lib"]
sys.path.remove(str(ADV))


def load_rule_dir(d, prefix):
    rules = {}
    for f in sorted(Path(d).glob("*.py")) if Path(d).exists() else []:
        m = _load(f"{prefix}_{f.stem}", f)
        for name in dir(m):
            if name.startswith("rule"):
                rules[f"{prefix}{f.stem}.{name}"] = getattr(m, name)
    return rules


# ───────────────────────── 引用解析（只用文本） ─────────────────────────
REF_RE = re.compile(r"第(\d+)日")


def refs_of(s):
    """句身里引用到的日子（句首日期已被 SENT_RE 剥掉，问句不在 sents 里）。"""
    return [int(d) for d in REF_RE.findall(s["body"])]


def ref_index(P):
    """day -> 该日的句子；以及每句引用到的句子列表、每句被谁引用。"""
    by_day = {s["day"]: s for s in P["sents"]}
    tgt = {id(s): [by_day[d] for d in refs_of(s) if d in by_day] for s in P["sents"]}
    citers = defaultdict(list)
    for s in P["sents"]:
        for t in tgt[id(s)]:
            citers[id(t)].append(s)
    return tgt, citers


def ref_rules(P):
    """v2 新增 G-b：沿「第 d 日」引用把值找回来的表面规则。"""
    C, ch = P["chrono"], P["chain"]
    tgt, citers = ref_index(P)
    v = G1._val
    out = {}
    rs = [s for s in C if tgt[id(s)] and any(t["vals"] for t in tgt[id(s)])]

    def rv(s):
        return next((v(t) for t in tgt[id(s)] if t["vals"]), None)

    def last(cond):
        hit = [s for s in rs if cond(s)]
        return rv(hit[-1]) if hit else None
    nm = lambda s: s["names"]  # noqa: E731
    both = lambda s: set(s["names"]) | {c for t in tgt[id(s)] for c in t["names"]}  # noqa: E731
    out["引用·最晚引用句"] = last(lambda s: True)
    out["引用·最早引用句"] = rv(rs[0]) if rs else None
    out["引用·链首在引用句"] = last(lambda s: ch[0] in nm(s))
    out["引用·链首链次在引用句"] = last(lambda s: ch[0] in nm(s) and ch[1] in nm(s))
    out["引用·全链在引用句"] = last(lambda s: set(ch) <= set(nm(s)))
    out["引用·全链在引用+被引"] = last(lambda s: set(ch) <= both(s))
    out["引用·前n-1在引用句末人在被引"] = last(
        lambda s: set(ch[:-1]) <= set(nm(s)) and any(ch[-1] in t["names"] for t in tgt[id(s)]))
    out["引用·末人在引用句"] = last(lambda s: ch[-1] in nm(s))
    out["引用·链首是引用句末名"] = last(lambda s: bool(nm(s)) and nm(s)[-1] == ch[0])
    out["引用·链首是引用句首名"] = last(lambda s: bool(nm(s)) and nm(s)[0] == ch[0])
    out["引用·链首不在引用句"] = last(lambda s: ch[0] not in nm(s))
    out["引用·链序同序"] = last(lambda s: [c for c in nm(s) if c in ch] == [c for c in ch if c in nm(s)]
                             and sum(c in nm(s) for c in ch) >= 2)
    for t in G1.TRICK + ("暗处", "旁听", "装作", "搜", "信", "识破", "原原本本", "底细"):
        out[f"引用·含「{t}」"] = last(lambda s, t=t: t in s["body"])
    # 014 §3.2 共享外壳捷径（coordinating agent 转）：「R 句摸清者是不是链首」→ 是取后一个 D 的值，否则取前一个（诱饵）的值
    refd = []
    for s in rs:
        for t in tgt[id(s)]:
            if t["vals"] and t not in refd:
                refd.append(t)
    refd.sort(key=C.index)
    if rs and refd:
        later, earlier = v(refd[-1]), v(refd[-2]) if len(refd) > 1 else v(refd[-1])
        lastR = rs[-1]
        for tag, isc1 in (("首名", lambda s: bool(nm(s)) and nm(s)[0] == ch[0]),
                          ("在句", lambda s: ch[0] in nm(s)),
                          ("非末名", lambda s: ch[0] in nm(s) and nm(s)[-1] != ch[0])):
            out[f"外壳·最晚R·链首{tag}→后D否则前D"] = later if isc1(lastR) else earlier
            hit = [s for s in rs if isc1(s)]
            out[f"外壳·任一R·链首{tag}→其所引否则前D"] = rv(hit[-1]) if hit else earlier
        vc = [s for s in C if s["vals"]]
        prev = [s for s in vc if C.index(s) < C.index(refd[-1])]
        out["外壳·最晚R链首首名→后D否则其前一带值句"] = later if nm(lastR) and nm(lastR)[0] == ch[0] else \
            (v(prev[-1]) if prev else None)
    # 被引最多 / 最晚被引
    cited = [s for s in C if citers.get(id(s)) and s["vals"]]
    if cited:
        out["引用·被引最多句"] = v(max(cited, key=lambda s: (len(citers[id(s)]), s["rank"] if "rank" in s else 0)))
        out["引用·最晚被引句"] = v(cited[-1])
        out["引用·被引句·最晚引用者最晚"] = v(max(cited, key=lambda s: max(C.index(x) for x in citers[id(s)])))
        nc = [s for s in C if s["vals"] and not citers.get(id(s))]
        out["引用·最晚未被引带值句"] = v(nc[-1]) if nc else None
    return out


def all_rules_v2(item, ver):
    X = item[ver]
    P = G1.parse(X["story"], X["question"], X["options"])
    r = {"v1·" + k: a for k, a in G1.surface_rules(P).items()}
    r.update({"v1·" + k: a for k, a in G1.model_rules(item, ver).items()})
    r.update(ref_rules(P))
    return r


# ───────────────────────── 邻字特征 ─────────────────────────
def mask(body, cast, options):
    for c in sorted(cast, key=len, reverse=True):
        body = body.replace(c, "Ｎ")
    for v in sorted(options, key=len, reverse=True):
        body = body.replace(v, "Ｖ")
    return body


def ctx_feats(s, P, tag):
    """链上人名左右各 2 字（遮蔽后）+ 链上两两顿号相连 + 在名单中。"""
    ch, b, cast, opts = P["chain"], s["body"], P["cast"], P["options"]
    n = len(ch)
    f = {}
    for k, c in enumerate(ch):
        tags = [f"k{k}", f"b{n - 1 - k}"]
        if c not in b:
            for t in tags:
                f[f"{tag}|{t}|absent"] = 1
            continue
        for m in re.finditer(re.escape(c), b):
            pre = mask(b[max(0, m.start() - 2):m.start()], cast, opts)
            post = mask(b[m.end():m.end() + 2], cast, opts)
            for t in tags:
                f[f"{tag}|{t}|p1{pre[-1:]}"] = 1
                f[f"{tag}|{t}|p2{pre}"] = 1
                f[f"{tag}|{t}|n1{post[:1]}"] = 1
                f[f"{tag}|{t}|n2{post}"] = 1
    for i in range(n):
        for j in range(i + 1, n):
            if LIB.adj(b, ch[i], ch[j]):
                f[f"{tag}|adj{i}{j}"] = 1
                f[f"{tag}|adjb{n - 1 - i}{n - 1 - j}"] = 1
    return f


def feats_v2(P, v, item_n, tgt, citers):
    """v1 浅层特征 + 引用特征 + 邻字特征（候选值所在最晚句 L、首句 F，及引用它们的最晚句 R）。"""
    f = G1.feats(P, v, item_n)
    if f is None:
        return None
    C = P["chrono"]
    sc = [s for s in C if v in s["vals"]]
    m = len(C)
    cits = [x for s in sc for x in citers.get(id(s), [])]
    f["ref_n"] = len(cits)
    f["ref_last"] = max((C.index(x) for x in cits), default=-1) / m
    f["ref_last_is_max_ref"] = float(bool(cits) and max(C.index(x) for x in cits) ==
                                     max((C.index(x) for x in C if tgt[id(x)]), default=-2))
    f.update(ctx_feats(sc[-1], P, "L"))
    f.update(ctx_feats(sc[0], P, "F"))
    if cits:
        R = max(cits, key=C.index)
        f.update(ctx_feats(R, P, "R"))
        for t in G1.TRICK:
            f[f"R_w_{t}"] = float(t in R["body"])
        f["R_nchain"] = len(set(R["names"]) & set(P["chain"]))
    else:
        f["R_none"] = 1.0
    return f


def build_xy(items, kind):
    rows = []
    for it in items:
        for ver in "AB":
            X = it[ver]
            P = G1.parse(X["story"], X["question"], X["options"])
            if kind == "v2":
                tgt, citers = ref_index(P)
            for v in X["options"]:
                fv = G1.feats(P, v, it["n"]) if kind == "v1" else feats_v2(P, v, it["n"], tgt, citers)
                if fv is None:
                    continue
                rows.append((it["pair_id"], ver, it["family"], v, fv, int(v == X["gold"]), f"{it['skel']}-{it['n']}"))
    return rows


def gc_eval(train, test, kind):
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.preprocessing import MaxAbsScaler
    dv = DictVectorizer()
    Xtr = dv.fit_transform([r[4] for r in train])
    Xte = dv.transform([r[4] for r in test])
    ytr = [r[5] for r in train]
    if kind == "LR":
        sc = MaxAbsScaler().fit(Xtr)
        m = LogisticRegression(max_iter=4000, C=1.0).fit(sc.transform(Xtr), ytr)
        p = m.predict_proba(sc.transform(Xte))[:, 1]
    else:
        m = GradientBoostingClassifier(random_state=0, n_estimators=200, max_depth=3).fit(Xtr, ytr)
        p = m.predict_proba(Xte)[:, 1]
    best = {}
    for r, s in zip(test, p):
        key = (r[0], r[1])
        if key not in best or s > best[key][0]:
            best[key] = (s, r[5])
    return {k: v[1] == 1 for k, v in best.items()}


def run_gc(dev, val, feat_kind, label):
    """feat_kind='v1'：v1 特征集原样（LR 用 StandardScaler，同 v1）；'v2'：加引用与邻字特征（稀疏）。"""
    from sklearn.model_selection import GroupKFold
    rd, rv = build_xy(dev, feat_kind), build_xy(val, feat_kind)
    res = {}
    for kind in ("LR", "GBM"):
        if feat_kind == "v1":
            keys = sorted({k for r in rd + rv for k in r[4]})
            ev = lambda tr, te: G1.gc_eval(tr, te, keys, kind)  # noqa: E731
        else:
            ev = lambda tr, te: gc_eval(tr, te, kind)  # noqa: E731
        groups = [r[2] for r in rd]
        corr = {}
        for tr, te in GroupKFold(n_splits=5).split(rd, groups=groups):
            corr.update(ev([rd[i] for i in tr], [rd[i] for i in te]))
        res[f"{label}{kind}·开发CV"] = G1.gc_pair_by_cell(corr, dev)
        res[f"{label}{kind}·开发→验证"] = G1.gc_pair_by_cell(ev(rd, rv), val)
    fam_ok = all(len({r[2] for r in rd if r[0] == pid}) == 1 for pid in {r[0] for r in rd})
    return res, fam_ok


# ───────────────────────── v1 子代理邻字 LR（ctx_clf 同法，回归用） ─────────────────────────
def ctxlr_rows(it, ver):
    X = it[ver]
    P = LIB.parse(X["story"], X["question"], list(X["options"]))
    ds = [s for s in P["chrono"] if s["fam"] == P["skel_fam"] and s["vals"]] if P["skel_fam"] else []
    if not ds:   # v2 新骨架没有 v1 装置族关键词：退到全部带值句
        ds = [s for s in P["chrono"] if s["vals"]]
    out = []
    ch = P["chain"]
    n = len(ch)
    for i, s in enumerate(ds):
        fam, b = s["fam"], s["body"]
        f = {}
        for k, c in enumerate(ch):
            tags = [f"k{k}", f"b{n - 1 - k}"]
            if c not in b:
                for t in tags:
                    f[f"{fam}|{t}|absent"] = 1
                continue
            for m in re.finditer(re.escape(c), b):
                pre = mask(b[max(0, m.start() - 2):m.start()], P["cast"], P["options"])
                post = mask(b[m.end():m.end() + 2], P["cast"], P["options"])
                for t in tags:
                    f[f"{fam}|{t}|p1{pre[-1:]}"] = 1
                    f[f"{fam}|{t}|p2{pre}"] = 1
                    f[f"{fam}|{t}|n1{post[:1]}"] = 1
                    f[f"{fam}|{t}|n2{post}"] = 1
        for a in range(n):
            for c2 in range(a + 1, n):
                if LIB.adj(b, ch[a], ch[c2]):
                    f[f"{fam}|adj{a}{c2}"] = 1
                    f[f"{fam}|adjb{n - 1 - a}{n - 1 - c2}"] = 1
        f[f"{fam}|n{n}"] = 1
        f[f"rev{len(ds) - 1 - i}"] = 1
        out.append((f, LIB.val(s), int(LIB.val(s) == X["gold"])))
    return out


def run_ctxlr(dev, val):
    """v1 子代理捷径 L：非 G3 题用邻字 LR 挑句，G3 题走 rule_g3_known；两口径。"""
    from sklearn.linear_model import LogisticRegression
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.model_selection import GroupKFold
    data = {(it["pair_id"], v): ctxlr_rows(it, v) for it in dev + val for v in "AB"}

    def fit(items):
        Xtr, ytr = [], []
        for it in items:
            for v in "AB":
                for f, _, y in data[(it["pair_id"], v)]:
                    Xtr.append(f)
                    ytr.append(y)
        dv = DictVectorizer()
        return dv, LogisticRegression(max_iter=4000, C=1.0).fit(dv.fit_transform(Xtr), ytr)

    def pred(dv, M, it, v):
        if it["g3"]:
            X = it[v]
            return safe(RH.rule_g3_known, X["story"], X["question"], list(X["options"])) == X["gold"]
        rs = data[(it["pair_id"], v)]
        if not rs:
            return False
        p = M.predict_proba(dv.transform([f for f, _, _ in rs]))[:, 1]
        return rs[max(range(len(rs)), key=lambda j: p[j])][1] == it[v]["gold"]

    ng_dev = [it for it in dev if not it["g3"]]
    corr = {}
    for tr, te in GroupKFold(n_splits=5).split(ng_dev, groups=[it["family"] for it in ng_dev]):
        dv, M = fit([ng_dev[i] for i in tr])
        for i in te:
            for v in "AB":
                corr[(ng_dev[i]["pair_id"], v)] = pred(dv, M, ng_dev[i], v)
    for it in dev:
        if it["g3"]:
            for v in "AB":
                corr[(it["pair_id"], v)] = pred(None, None, it, v)
    res = {"v1邻字LR·开发CV": G1.gc_pair_by_cell(corr, dev)}
    dv, M = fit(ng_dev)
    cv = {(it["pair_id"], v): pred(dv, M, it, v) for it in val for v in "AB"}
    res["v1邻字LR·开发→验证"] = G1.gc_pair_by_cell(cv, val)
    return res


# ───────────────────────── 主流程 ─────────────────────────
def gate_a(items):
    keep, void = [], []
    for it in items:
        errs = gen_v2.verify_item(it)
        ok, why = certify_del_v2.cross_check(it)
        tok, twhy = textcheck_v2.check_item(it)
        if errs or not ok or not tok:
            void.append(dict(pair_id=it["pair_id"], errs=errs, certify=why, textcheck=twhy))
        else:
            keep.append(it)
    return keep, void


def rule_table(cells, Dd, Dv, names, fn_of):
    tab = {}
    for c in cells:
        row = {}
        for nm in names:
            fn = fn_of(nm)
            ad, kd = pair_acc(Dd[c], fn)
            av, kv = pair_acc(Dv[c], fn)
            row[nm] = (ad, kd, av, kv)
        tab[c] = row
    return tab


def text_rule(fn):
    return lambda it, ver: safe(fn, it[ver]["story"], it[ver]["question"], list(it[ver]["options"]))


def run(version, use_gc=True):
    vd = HERE / version
    dev = [json.loads(l) for l in (vd / f"{TAG}dev.jsonl").open()]
    val = [json.loads(l) for l in (vd / f"{TAG}val.jsonl").open()]
    dev, void_d = gate_a(dev)
    val, void_v = gate_a(val)
    cells = [f"{s}-{n}" for s in gen_v2.SKELS for n in (3, 4)]
    Dd, Dv = G1.by_cell(dev), G1.by_cell(val)
    cache = {}

    def rules_of(it, ver):
        k = (it["pair_id"], ver)
        if k not in cache:
            cache[k] = all_rules_v2(it, ver)
        return cache[k]
    names = sorted({k for it in dev + val for ver in "AB" for k in rules_of(it, ver)})
    gb = rule_table(cells, Dd, Dv, names, lambda nm: (lambda it, ver: rules_of(it, ver).get(nm)))
    # 回归：v1 外审规则 + v1 子代理手写规则（G-b 里的 v1· 规则在报告中另算一份回归）
    reg_rules = load_rule_dir(V1 / "gd_rules", "v1gd·")
    reg_rules.update({f"v1hand·{n}": getattr(RH, n) for n in dir(RH) if n.startswith("rule_")})
    reg = rule_table(cells, Dd, Dv, list(reg_rules), lambda nm: text_rule(reg_rules[nm]))
    gc, fam_ok, reg_gc = {}, None, {}
    if use_gc:
        gc, fam_ok = run_gc(dev, val, "v2", "")
        reg_gc, _ = run_gc(dev, val, "v1", "v1特征")
        reg_gc.update(run_ctxlr(dev, val))
    gd_rules = load_rule_dir(HERE / "gd_rules", "")
    gd = {}
    for c in cells:
        gd[c] = {nm: (pair_acc(Dd[c], text_rule(fn)), pair_acc(Dv[c], text_rule(fn))) for nm, fn in gd_rules.items()}
    return dict(dev=dev, val=val, void_d=void_d, void_v=void_v, cells=cells, Dd=Dd, Dv=Dv, gb=gb, gc=gc,
                gc_fam_ok=fam_ok, gd=gd, gd_names=list(gd_rules), reg=reg, reg_gc=reg_gc)


def _nz(x):
    return x if x == x else 0


def report(R, version):
    L = []
    L.append(f"# exp015 过门表 · 生成器 {version}\n")
    L.append(f"> 由 `gates_v2.py --version {version} --report` 生成；阈值：成对准确率 > {THR} 即不合格。G-d 只在验证集上判。"
             "回归列 = v1 全部 G-b 规则、v1 G-c 两分类器（v2 开发集重训）、v1 子代理邻字 LR、v1 gd_rules、v1 rules_hand；"
             "任一 > .40 即「回归击穿」，计入未过门。\n")
    L.append(f"G-a 作废（verify_item + certify_del_v2 + textcheck_v2）：开发集 {len(R['void_d'])} 对，验证集 {len(R['void_v'])} 对。"
             f"G-c 家族分组核查：{R['gc_fam_ok']}。\n")
    L.append("| 格 | 开发/验证对数 | 强组/前缀组 | G3 | G-a | G-b 最高规则（开发 / 验证） | G-b | G-c 最高（口径） | G-c | "
             "G-d 最高（验证） | G-d | 回归最高（开发 / 验证） | 回归 | 结论 |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    verdicts = {}
    for c in R["cells"]:
        dd, dv = R["Dd"][c], R["Dv"][c]
        nd, nv = len(dd), len(dv)
        sp = f"{sum(i['group'] == 'strong' for i in dd + dv)}/{sum(i['group'] == 'prefix' for i in dd + dv)}"
        g3 = sum(i["g3"] for i in dd + dv)
        ga = "过" if nd and nv else "—"
        row = R["gb"][c]
        worst = max(row.items(), key=lambda kv: max(_nz(kv[1][0]), _nz(kv[1][2])))
        wb = max(_nz(worst[1][0]), _nz(worst[1][2]))
        gb_ok = wb <= THR
        gcs = [(k, R["gc"][k].get(c, (float("nan"), 0, 0))) for k in R["gc"]]
        wc = max(gcs, key=lambda kv: _nz(kv[1][0])) if gcs else ("—", (float("nan"), 0, 0))
        gc_ok = all(_nz(v[0]) <= THR for _, v in gcs)
        gds = [(k, v[1]) for k, v in R["gd"][c].items()]
        wd = max(gds, key=lambda kv: _nz(kv[1][0])) if gds else ("—", (float("nan"), 0))
        gd_ok = all(_nz(v[0]) <= THR for _, v in gds)
        gd_txt = f"{fmt(wd[1][0])}（{wd[0]}）" if gds else "未跑"
        # 回归：v1· G-b 规则 + 外审/手写规则 + v1 G-c/邻字 LR
        regs = [(k, max(_nz(v[0]), _nz(v[2])), f"{fmt(v[0])} / {fmt(v[2])}")
                for k, v in list(R["reg"][c].items()) + [(k, v) for k, v in row.items() if k.startswith("v1·")]]
        regs += [(k, _nz(v.get(c, (float("nan"),))[0]), fmt(v.get(c, (float("nan"),))[0])) for k, v in R["reg_gc"].items()]
        wr = max(regs, key=lambda x: x[1])
        reg_ok = wr[1] <= THR
        full = nd >= 20 and nv >= 20
        failed = [g for g, ok in (("G-b", gb_ok), ("G-c", gc_ok), ("G-d", gd_ok), ("回归", reg_ok)) if not ok]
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
                 f"{'过' if gc_ok else '不合格'} | {gd_txt} | {'过' if gd_ok and gds else ('不合格' if gds else '—')} | "
                 f"{wr[2]}（{wr[0]}） | {'过' if reg_ok else '回归击穿'} | {concl} |")
    L.append("")
    L.append("结论措辞照预登记「七」：「本生成器 " + version + " 在骨架 X 的 n 阶上过 / 未过四道门」；门「过了」只读作"
             "「这些规则 / 这两个分类器 / 这两路外审在本样本上没找到 > .40 的捷径」。20 对下的「未检出」不能读作「没有」。")
    return "\n".join(L), verdicts


def detail(R):
    out = {"G-b": {}, "G-c": R["gc"], "G-d": {}, "回归·规则": {}, "回归·分类器": R["reg_gc"]}
    for c in R["cells"]:
        out["G-b"][c] = {k: dict(dev=v[0], dev_k=v[1], val=v[2], val_k=v[3]) for k, v in R["gb"][c].items()}
        out["回归·规则"][c] = {k: dict(dev=v[0], dev_k=v[1], val=v[2], val_k=v[3]) for k, v in R["reg"][c].items()}
        out["G-d"][c] = {k: dict(dev=v[0][0], val=v[1][0], val_k=v[1][1]) for k, v in R["gd"][c].items()}
    out["void"] = dict(dev=R["void_d"], val=R["void_v"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v2")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--no-gc", action="store_true")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    global TAG
    TAG = a.tag
    R = run(a.version, use_gc=not a.no_gc)
    md, _ = report(R, a.version)
    vd = HERE / a.version
    (vd / f"{TAG}gates_report.md").write_text(md + "\n")
    (vd / f"{TAG}gates_detail.json").write_text(json.dumps(detail(R), ensure_ascii=False, indent=1, default=str))
    print(md)


if __name__ == "__main__":
    main()
