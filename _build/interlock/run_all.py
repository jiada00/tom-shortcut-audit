"""exp017 主复算脚本：生成（缺文件时）→ 认证 → 咬合统计 → 规则族 F0–F7 → 学习型浅层门 F8 → 击穿判定 → 表。

  uv run --with scikit-learn python _build/interlock/run_all.py            # 正式：dev + val
  uv run --with scikit-learn python _build/interlock/run_all.py --pilot    # 试跑集（dev 位放 pilot，val 位空）

输出：_build/interlock/out/tables[_pilot].json，docs/experiments/exp017-interlock/tables[_pilot].md
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import re
import sys
import os

# 只读的 F3 手写规则里有 set 迭代，有效选项率随哈希种子漂移 → 固定种子后重启自身
if os.environ.get("PYTHONHASHSEED") != "0":
    os.environ["PYTHONHASHSEED"] = "0"
    os.execv(sys.executable, [sys.executable] + sys.argv)
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "out"
DOC = ROOT / "docs" / "experiments" / "exp017-interlock"
sys.path.insert(0, str(HERE))
import core as C  # noqa: E402
import tpl as T  # noqa: E402
import rules as R  # noqa: E402
import textcheck as TC  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


ILGEN = _load("ilgen", HERE / "gen.py")
# 载入 exp015 v2 门（它会按自己的方式载入 v1 gates、rules_hand、lib；全部只读）
G2 = _load("gates_v2_ro", ROOT / "_build" / "narrgen2" / "gates_v2.py")
G1, RH = G2.G1, G2.RH
CELLS = [f"{s}-{n}" for s, n in ILGEN.CELLS]


def sha8(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:8]


def ensure(split, per):
    p = OUT / f"{split}.jsonl"
    if not p.exists():
        OUT.mkdir(exist_ok=True)
        with p.open("w") as f:
            for ci, (skel, n) in enumerate(ILGEN.CELLS):
                for sd in ILGEN.seeds_for(split, ci, per):
                    f.write(json.dumps(ILGEN.gen_one(sd, skel, n, split), ensure_ascii=False) + "\n")
    return [json.loads(l) for l in p.open()], sha8(p)


def cell(it):
    return f"{it['skel']}-{it['n']}"


def normX(X):
    Y = dict(X)
    Y["story"] = R.normalize(X["story"])
    return Y


# ───────────────────────── 认证（G-a） ─────────────────────────
def certify(items):
    keep, void, gen_fail = [], [], []
    for it in items:
        if it.get("failed"):
            gen_fail.append(it["pair_id"])
            continue
        c = TC.certify(it)
        if c["ok"] and c["A"]["specs_match"] and c["B"]["specs_match"]:
            keep.append(it)
        else:
            void.append(dict(pair_id=it["pair_id"], why=c))
    return keep, void, gen_fail


# ───────────────────────── 咬合与布置统计 ─────────────────────────
SPEAKER = {"staged": "sp", "letter": "w", "pretend": "sp", "intel": "sp", "misaddr": "sp"}


def auc(pos, neg):
    if not pos or not neg:
        return float("nan")
    s = 0.0
    for p in pos:
        for q in neg:
            s += 1.0 if p > q else .5 if p == q else 0.0
    return s / (len(pos) * len(neg))


def interlock_stats(items):
    by = defaultdict(list)
    for it in items:
        by[cell(it)].append(it)
    rows = {}
    tot = defaultdict(list)
    for c in CELLS:
        its = by.get(c, [])
        if not its:
            continue
        d = dict(pairs=len(its))
        kmins = Counter((it["A"]["k_min"], it["B"]["k_min"]) for it in its)
        d["kmin"] = {f"{a}/{b}": k for (a, b), k in kmins.items()}
        d["trace_len_ok"] = sum(len(it[v]["trace"]) == it["n"] for it in its for v in "AB")
        d["kinds_distinct"] = sum(len(set(it[v]["trace_kinds"])) == it["n"] for it in its for v in "AB")
        d["chain_in_N"] = sum(all(x in it[v]["N"] for x in it[v]["trace"]) for it in its for v in "AB")
        d["prefix_ok"] = sum(it[v]["prefix_ok"] for it in its for v in "AB")
        d["strong"] = sum(it[v]["strong"] for it in its for v in "AB")
        d["tries_mean"] = round(sum(it["tries"] for it in its) / len(its), 1)
        d["j"] = dict(Counter(it["meta"]["j"] for it in its))
        d["m_mean"] = round(sum(len(it["A"]["specs"]) for it in its) / len(its), 1)
        d["opts_mean"] = round(sum(len(it["A"]["options"]) for it in its) / len(its), 1)
        # 反追逐布置
        lazy_ev, src_ne = 0, 0
        twins, layers_ = 0, 0
        c1role = Counter()
        for it in its:
            sp = {s["id"]: s for s in it["A"]["specs"]}
            for x in it["A"]["trace"][:-1]:
                s = sp[x]
                lazy_ev += 1
                src_ne += s["sigma"] != [s["roles"][SPEAKER[s["kind"]]]]
            tags = {s["tag"] for s in it["A"]["specs"]}
            layers_ += it["n"]
            twins += sum(f"twin{k}" in tags for k in range(1, it["n"] + 1))
            top = sp[it["A"]["trace"][0]]
            role = [r for r, v in top["roles"].items() if v == it["chain"][0] or (isinstance(v, list) and it["chain"][0] in v)]
            c1role[f"{top['kind']}.{role[0] if role else '—'}"] += 1
        d["src_ne_speaker"] = round(src_ne / lazy_ev, 3)
        d["twin_share"] = round(twins / layers_, 3)
        d["c1_role"] = dict(c1role)
        # R1
        lit_pos, lit_neg, men_pos, men_neg = [], [], [], []
        for it in its:
            for v in "AB":
                X = it[v]
                for o in X["options"]:
                    lit = float(o in X["story"])
                    men = X["story"].count(o) + X["story"].count(T.ALIAS[o])
                    (lit_pos if o == X["gold"] else lit_neg).append(lit)
                    (men_pos if o == X["gold"] else men_neg).append(men)
        d["auc_literal"] = round(auc(lit_pos, lit_neg), 3)
        d["auc_mentions"] = round(auc(men_pos, men_neg), 3)
        for k in ("lit_pos", "lit_neg", "men_pos", "men_neg"):
            tot[k] += locals()[k]
        tot["src"].append((src_ne, lazy_ev))
        rows[c] = d
    allrow = dict(auc_literal=round(auc(tot["lit_pos"], tot["lit_neg"]), 3),
                  auc_mentions=round(auc(tot["men_pos"], tot["men_neg"]), 3),
                  src_ne_speaker=round(sum(a for a, _ in tot["src"]) / max(1, sum(b for _, b in tot["src"])), 3))
    return rows, allrow


# ───────────────────────── 规则族 F0–F7 ─────────────────────────
def load_rule_dir(d, prefix):
    out = {}
    for f in sorted(Path(d).glob("*.py")):
        m = _load(f"{prefix}_{f.stem}_il", f)
        for nm in dir(m):
            if nm.startswith("rule"):
                out[f"{prefix}{f.stem}.{nm}"] = getattr(m, nm)
    return out


GD = {}
GD.update(load_rule_dir(ROOT / "_build" / "narrgen" / "gd_rules", "v1gd·"))
GD.update(load_rule_dir(ROOT / "_build" / "narrgen2" / "gd_rules", "v2gd·"))
HAND = {f"hand·{n}": getattr(RH, n) for n in dir(RH) if n.startswith("rule_")}


def answers(X):
    """一版题 → {规则名: 答案}（F1–F7；F0 另算）。"""
    out = {}
    for tag, Y in (("", X), ("n", normX(X))):
        st, q, op = Y["story"], Y["question"], list(Y["options"])
        P = G1.safe(G1.parse, st, q, op)
        if P is not None:
            for k, v in (G1.safe(G1.surface_rules, P) or {}).items():
                out[f"F1{tag}·{k}"] = v
            for k, v in (G1.safe(G2.ref_rules, P) or {}).items():
                out[f"F4{tag}·{k}"] = v
        for k, fn in GD.items():
            out[f"F2{tag}·{k}"] = G1.safe(fn, st, q, op)
        for k, fn in HAND.items():
            out[f"F3{tag}·{k}"] = G1.safe(fn, st, q, op)
    out.update(R.all_rules2(X))
    return out


R2 = _load("r2_rules_ro", ROOT / "docs" / "tasks" / "interlock" / "review" / "r2_rules.py")


def judged(r):
    """F0 基线与 REF（求解参照）不参与击穿判定。"""
    return not (r.startswith("F0·") or r.startswith("REF·"))


def f11(X):
    """F11 = 评审② 规则（看正式结果后加入，修订记录 R3）；REPLAY 那条做了全局重放，记为求解参照。"""
    out = {}
    for nm, fn in R2.RULES.items():
        try:
            a = fn(X)
        except Exception:
            a = X["options"][0]
        out[("REF·" if nm in R2.REPLAY else "F11·") + nm] = a
    return out


def f0(it, X):
    return {"F0·第一个选项": X["options"][0], "F0·只答现实": X["layers"][0]}


# ───────────────────────── F8 学习型浅层门 ─────────────────────────
def allname_ctx(s, P, tag):
    """③ 该句里全部人名的邻字（左右 2 字，人名 Ｎ、值 Ｖ），人名按「问句链第几位 / 链外」打标。"""
    ch, b, cast, opts = P["chain"], s["body"], P["cast"], P["options"]
    f = {}
    for c in cast:
        if c not in b:
            continue
        ks = [f"k{i}" for i, x in enumerate(ch) if x == c] or ["o"]
        for m in re.finditer(re.escape(c), b):
            pre = G2.mask(b[max(0, m.start() - 2):m.start()], cast, opts)
            post = G2.mask(b[m.end():m.end() + 2], cast, opts)
            for t in ks:
                f[f"{tag}|{t}|p2{pre}"] = 1
                f[f"{tag}|{t}|n2{post}"] = 1
                f[f"{tag}|{t}|p1{pre[-1:]}"] = 1
                f[f"{tag}|{t}|n1{post[:1]}"] = 1
    return f


def feat_rows(it, ver, kind):
    X = normX(it[ver])
    raw = it[ver]["story"]
    P = G1.parse(X["story"], X["question"], list(X["options"]))
    if kind == "v2":
        tgt, citers = G2.ref_index(P)
    rows = []
    for v in X["options"]:
        if kind == "v1":
            f = G1.feats(P, v, it["n"])
        elif kind == "v2":
            f = G2.feats_v2(P, v, it["n"], tgt, citers)
        else:
            f = G1.feats(P, v, it["n"])
            if f is not None:
                sc = [s for s in P["chrono"] if v in s["vals"]]
                f.update(allname_ctx(sc[-1], P, "L"))
                f.update(allname_ctx(sc[0], P, "F"))
        if f is None:
            continue
        f = dict(f)
        f["lit_cnt"] = raw.count(v)
        f["alias_cnt"] = raw.count(T.ALIAS[v])
        rows.append((v, f, int(v == X["gold"])))
    return rows


def run_f8(dev, val):
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.preprocessing import MaxAbsScaler
    from sklearn.model_selection import GroupKFold
    res = {}
    for kind, models in (("v1", ("LR", "GBM")), ("v2", ("LR",)), ("all", ("LR",))):
        data = {(it["pair_id"], v): feat_rows(it, v, kind) for it in dev + val for v in "AB"}
        for mname in models:
            def fit(items):
                Xs, ys = [], []
                for it in items:
                    for v in "AB":
                        for _, f, y in data[(it["pair_id"], v)]:
                            Xs.append(f)
                            ys.append(y)
                dv = DictVectorizer()
                Xm = dv.fit_transform(Xs)
                if mname == "LR":
                    sc = MaxAbsScaler()
                    M = LogisticRegression(max_iter=4000, C=1.0).fit(sc.fit_transform(Xm), ys)
                    return lambda F: M.predict_proba(sc.transform(dv.transform(F)))[:, 1]
                M = GradientBoostingClassifier(random_state=0).fit(Xm.toarray(), ys)
                return lambda F: M.predict_proba(dv.transform(F).toarray())[:, 1]

            def pred(score, it, v):
                rs = data[(it["pair_id"], v)]
                p = score([f for _, f, _ in rs])
                return rs[max(range(len(rs)), key=lambda j: p[j])][0]

            name = f"F8·{ {'v1': 'v1特征', 'v2': 'v2邻字(链上人名)', 'all': '邻字(全部人名)'}[kind]}·{mname}"
            ans_dev = {}
            for tr, te in GroupKFold(n_splits=5).split(dev, groups=[it["family"] for it in dev]):
                sc_ = fit([dev[i] for i in tr])
                for i in te:
                    for v in "AB":
                        ans_dev[(dev[i]["pair_id"], v)] = pred(sc_, dev[i], v)
            ans_val = {}
            if val:
                sc_ = fit(dev)
                for it in val:
                    for v in "AB":
                        ans_val[(it["pair_id"], v)] = pred(sc_, it, v)
            res[name] = (ans_dev, ans_val)
    return res


# ───────────────────────── 击穿判定 ─────────────────────────
def binom_sf(k, n, p):
    """P(X >= k)。"""
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def wilson(k, n, z=1.96):
    return G1.wilson(k, n, z)


def evaluate(split_items, rule_ans):
    """split_items: {"dev": [...], "val": [...]}；rule_ans[split][rule][(pid, ver)] = 答案。
    返回 table[rule][split][cell] = (k, N, acc)，以及基线。"""
    tab = defaultdict(lambda: defaultdict(dict))
    base = defaultdict(dict)
    for sp, items in split_items.items():
        by = defaultdict(list)
        for it in items:
            by[cell(it)].append(it)
        for c, its in by.items():
            N = len(its)
            rnd = sum(1 / len(it["A"]["options"]) ** 2 for it in its) / N
            accs = {}
            for rname, A in rule_ans[sp].items():
                k = sum(A.get((it["pair_id"], "A")) == it["A"]["gold"] and A.get((it["pair_id"], "B")) == it["B"]["gold"]
                        for it in its)
                ku = sum(A.get((it["pair_id"], v)) == it[v]["gold"] for it in its for v in "AB")
                kv = sum(A.get((it["pair_id"], v)) in it[v]["options"] for it in its for v in "AB")
                tab[rname][sp][c] = (k, N, k / N, ku / (2 * N), kv / (2 * N))
                if rname.startswith("F0·"):
                    accs[rname] = k / N
            b = max(list(accs.values()) + [rnd])
            base[sp][c] = dict(b=b, rnd=rnd, **accs)
    return tab, base


M_FROZEN = 6000   # 预登记冻结的 Bonferroni 次数上限（规则数 × 格 × 集），见 readme §6；实际检验数不得超过它


def judge(tab, base):
    tests = [(r, sp, c) for r in tab if judged(r) for sp in tab[r] for c in tab[r][sp]]
    M = M_FROZEN
    assert len(tests) <= M_FROZEN, (len(tests), M_FROZEN)
    alpha = .05 / M
    broken = []
    for r, sp, c in tests:
        k, N, acc = tab[r][sp][c][:3]
        b = base[sp][c]["b"]
        p0 = max(b, base[sp][c]["rnd"])
        if acc - b >= .20 and binom_sf(k, N, p0) < alpha:
            broken.append((r, sp, c, k, N, round(acc, 3), round(b, 3)))
    return broken, M, alpha


def top2(items):
    by = defaultdict(list)
    for it in items:
        cs = [R.f9_cands(it[v]) for v in "AB"]
        by[cell(it)].append(all(set(c) == {it["A"]["gold"], it["B"]["gold"]} for c in cs))
    return {c: round(sum(v) / len(v), 3) for c, v in by.items()}


# ───────────────────────── 主流程 ─────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--smoke", help="冒烟：只跑给定 jsonl（不算正式数）")
    a = ap.parse_args()
    tag = "_pilot" if a.pilot else "_smoke" if a.smoke else ""
    if a.smoke:
        p = Path(a.smoke)
        raw = {"dev": ([json.loads(l) for l in p.open()], sha8(p))}
    elif a.pilot:
        raw = {"dev": ensure("pilot", 10)}
    else:
        raw = {"dev": ensure("dev", 40), "val": ensure("val", 40)}
    hashes = {sp: h for sp, (_, h) in raw.items()}
    S, cert = {}, {}
    for sp, (items, _) in raw.items():
        keep, void, gfail = certify(items)
        S[sp] = keep
        cert[sp] = dict(total=len(items), gen_fail=gfail, void=[v["pair_id"] for v in void], kept=len(keep),
                        per_cell=dict(Counter(cell(it) for it in keep)))
        print(f"[{sp}] {len(items)} 对，生成失败 {len(gfail)}，认证作废 {len(void)}，保留 {len(keep)}", flush=True)
    stats = {sp: interlock_stats(S[sp]) for sp in S}
    rule_ans = {}
    for sp, items in S.items():
        A = defaultdict(dict)
        for it in items:
            for v in "AB":
                X = it[v]
                for k, ans in {**f0(it, X), **answers(X), **f11(X)}.items():
                    A[k][(it["pair_id"], v)] = ans
        rule_ans[sp] = dict(A)
        print(f"[{sp}] 规则 {len(A)} 条", flush=True)
    f8 = run_f8(S["dev"], S.get("val", []))
    for name, (ad, av) in f8.items():
        rule_ans["dev"][name + "·CV"] = ad
        if "val" in S:
            rule_ans["val"][name + "·开发→验证"] = av
    tab, base = evaluate(S, rule_ans)
    broken, M, alpha = judge(tab, base)
    # 每格最强规则
    best = defaultdict(dict)
    for sp in S:
        for c in CELLS:
            cand = [(tab[r][sp][c][2], r) for r in tab if sp in tab[r] and c in tab[r][sp] and judged(r)]
            if cand:
                acc, r = max(cand)
                k, N, _, un, _ = tab[r][sp][c]
                best[sp][c] = (r, k, N, round(acc, 3), wilson(k, N), round(un, 3))
    fam_best = defaultdict(lambda: defaultdict(dict))
    for r in tab:
        fam = r.split("·")[0].rstrip("n")
        for sp in tab[r]:
            for c, (k, N, acc, un, vr) in tab[r][sp].items():
                cur = fam_best[fam][sp].get(c)
                if cur is None or acc > cur[2]:
                    fam_best[fam][sp][c] = (r, k, acc)
    out = dict(hashes=hashes, cert=cert, stats=stats, base=base, broken=broken, M=M, alpha=alpha, best=best,
               fam_best=fam_best, gt40=[(r, sp, c, tab[r][sp][c]) for r in tab if judged(r)
                                        for sp in tab[r] for c in tab[r][sp] if tab[r][sp][c][2] > .40],
               unpaired_best={sp: {c: max(((tab[r][sp][c][3], r) for r in tab if sp in tab[r] and c in tab[r][sp]
                                           and judged(r)), default=None) for c in CELLS} for sp in S},
               valid_rate={fam: {sp: round(sum(tab[r][sp][c][4] for r in tab if r.split("·")[0] == fam and sp in tab[r]
                                               for c in tab[r][sp]) / max(1, sum(1 for r in tab if r.split("·")[0] == fam
                                               and sp in tab[r] for c in tab[r][sp])), 3) for sp in S}
                           for fam in ("F1", "F1n", "F2", "F2n", "F3", "F3n", "F4", "F4n")},
               top2={sp: top2(S[sp]) for sp in S},
               table={r: {sp: tab[r][sp] for sp in tab[r]} for r in tab})
    (OUT / f"tables{tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=list))
    write_md(out, DOC / f"tables{tag}.md", list(S))
    print(f"击穿 {len(broken)} 处（M={M}，α={alpha:.2e}）；表 → {DOC / f'tables{tag}.md'}")


def write_md(o, path, splits):
    L = ["# exp017 过门表（run_all.py 自动生成，勿手改）", "",
         f"题集 sha256 前 8 位：{o['hashes']}。成对计分。击穿 = acc − 最强基线 ≥ .20 且二项检验 p < .05/M（M = {o['M']}，α = {o['alpha']:.2e}）。", ""]
    L += ["## 认证", "", "| 集 | 总对数 | 生成失败 | 认证作废 | 保留 | 每格保留 |", "|---|---|---|---|---|---|"]
    for sp in splits:
        c = o["cert"][sp]
        L.append(f"| {sp} | {c['total']} | {len(c['gen_fail'])} | {len(c['void'])} | {c['kept']} | {c['per_cell']} |")
    for sp in splits:
        rows, allrow = o["stats"][sp]
        L += ["", f"## 咬合与布置（{sp}）", "",
              f"全体：R1 字面 AUC {allrow['auc_literal']} · 提及次数 AUC {allrow['auc_mentions']} · 读取源≠说者 {allrow['src_ne_speaker']}", "",
              "| 格 | 对 | k_min(A/B) | 链长=n | 换装置 | 链⊆N | 前缀 | 强 | tries | j | 句数 | 选项 | src≠说者 | 诱饵率 | R1字面AUC | 提及AUC | c1 在顶层的角色 |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for c, d in rows.items():
            L.append(f"| {c} | {d['pairs']} | {d['kmin']} | {d['trace_len_ok']}/{2 * d['pairs']} | {d['kinds_distinct']} | {d['chain_in_N']} | "
                     f"{d['prefix_ok']} | {d['strong']} | {d['tries_mean']} | {d['j']} | {d['m_mean']} | {d['opts_mean']} | "
                     f"{d['src_ne_speaker']} | {d['twin_share']} | {d['auc_literal']} | {d['auc_mentions']} | {d['c1_role']} |")
    for sp in splits:
        L += ["", f"## 每格最强规则与基线（{sp}）", "", "| 格 | 最强基线 b | 随机期望 | 最强规则 | k/N | acc | Wilson 95% | 击穿 | 非成对最强 | F9 top-2 覆盖 |", "|---|---|---|---|---|---|---|---|---|---|"]
        bro = {(r, s, c) for r, s, c, *_ in o["broken"]}
        for c in CELLS:
            if c not in o["best"][sp]:
                continue
            r, k, N, acc, w, _ = o["best"][sp][c]
            b = o["base"][sp][c]
            hit = [x for x in bro if x[1] == sp and x[2] == c]
            ub = o["unpaired_best"][sp][c]
            L.append(f"| {c} | {b['b']:.3f} | {b['rnd']:.3f} | {r} | {k}/{N} | {acc:.3f} | {w} | {'**是**（' + str(len(hit)) + ' 条）' if hit else '否'} | "
                     f"{ub[0]:.3f} {ub[1]} | {o['top2'][sp].get(c, '')} |")
    L += ["", "## 各族最强（成对准确率，dev / val 每格取族内最高）", "", "| 族 | " + " | ".join(CELLS) + " |", "|---|" + "---|" * len(CELLS)]
    for fam in sorted(o["fam_best"]):
        for sp in splits:
            if sp not in o["fam_best"][fam]:
                continue
            cells = [f"{o['fam_best'][fam][sp][c][2]:.2f}" if c in o["fam_best"][fam][sp] else "" for c in CELLS]
            L.append(f"| {fam}·{sp} | " + " | ".join(cells) + " |")
    L += ["", "## F1–F4 适配器产出合法选项的比例（附报）", "", "| 族 | " + " | ".join(splits) + " |", "|---|" + "---|" * len(splits)]
    for fam, d in o["valid_rate"].items():
        L.append(f"| {fam} | " + " | ".join(str(d[sp]) for sp in splits) + " |")
    L += ["", f"## 击穿清单（{len(o['broken'])} 处）", ""]
    for r, sp, c, k, N, acc, b in o["broken"]:
        L.append(f"- {sp} · {c} · {r}：{k}/{N} = {acc}（b = {b}）")
    L += ["", f"## 对照：exp015 口径「成对 > .40」（{len(o['gt40'])} 处）", ""]
    for r, sp, c, (k, N, acc, *_) in o["gt40"]:
        L.append(f"- {sp} · {c} · {r}：{k}/{N} = {acc:.3f}")
    path.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
