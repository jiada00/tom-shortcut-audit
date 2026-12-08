"""exp020 主脚本：生成（缺失时）→ 独立认证 → 规则族 + 学习型浅层门 → 成对计分 → 击穿判定 → tables.md / out/tables.json。

用法（仓库根目录）：
  PYTHONHASHSEED=0 uv run --with scikit-learn python _build/levelk/run_all.py [--pilot | --smoke FILE] [--post]
--post：接入评审②的事后族（[internal task record, unpublished]，若存在），单列为 P 族。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import random
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / "out"
sys.path.insert(0, str(HERE))
import cert  # noqa: E402
import gen  # noqa: E402
import rules as RL  # noqa: E402
import world as W  # noqa: E402

KS = (1, 2, 3, 4)
M_TESTS = 3000          # Bonferroni 上限（冻结）
MARGIN = 0.20
ALPHA = 0.05
PER = {"dev": 100, "val": 100, "pilot": 10, "diagdev": 100, "diagval": 100, "r1dev": 100, "r1val": 100, "r2dev": 100, "r2val": 100}
GATED = ("D", "D′", "R", "G", "S", "S′", "X", "C", "P")   # 参与击穿判定的族（C 判但只进附判；G2+ 只报告）
JUDGE_KS = (3, 4)        # 进判定的格（评审① F9.1）
P_SPLITS = ("diagdev", "diagval")   # 事后族 P 只在新种子段上判（评审① F4）


def sha8(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:8]


ROUND_GEN = {1: ["--gate", "--gate-fams", "D", "--ks", "3", "--max-tries", "100000"],   # 修订 R2
             2: ["--gate", "--gate-fams", "D", "--ks", "3", "--max-tries", "150000",       # 修订 R3
                 "--edit-roles", "base:O,swap:O,w:O→O,w:O→T"]}


def ensure(split, per, extra=()):
    p = OUT / f"{split}.jsonl"
    if not p.exists():
        subprocess.run([sys.executable, str(HERE / "gen.py"), "--split", split, "--per", str(per), "--out", str(p),
                        *extra], check=True)
    return p


def load(p):
    return [json.loads(l) for l in open(p)]


def view(V):
    """规则能看到的：规格（无金标）、文本、问句、选项。"""
    return dict(spec=V["spec"], text=V["text"], question=V["question"], options=V["options"])


def binom_sf(k, n, p):
    """P(X ≥ k)，X ~ Bin(n, p)。"""
    if k <= 0:
        return 1.0
    return sum(math.comb(n, i) * p**i * (1 - p)**(n - i) for i in range(k, n + 1))


def wilson(x, n, z=1.96):
    if n == 0:
        return (0, 0)
    ph = x / n
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return (max(0, c - h), min(1, c + h))


# ───────────────────────── 学习型浅层门 G ─────────────────────────
def feat_struct(X):
    """G1 逐候选结构特征。只用到他人的 ≤ k−2 层与 target 的 ≤ k−1 层（不给他人的 k−1 层，否则线性末步即求解）。"""
    S = X["spec"]
    t, k = S["target"], S["k"]
    o1, o2 = RL.roles(S)
    P = RL.iterate(S, k - 1)
    rows = []
    for pos, o in enumerate(X["options"]):
        b = S["base"][t][o]
        rank = sorted(S["base"][t].values()).index(b)
        f = {"b": b, f"rank{rank}": 1, f"pos{pos}": 1, f"k{k}": 1}
        for tag, j in (("o1", o1), ("o2", o2)):
            wj = S["w"][t][j]
            f[f"w_{tag}"] = wj
            f[f"av_{tag}"] = int(o in S["avail"][j])
            f[f"wj_back_{tag}"] = S["w"][j][t]
            for m in range(0, max(k - 1, 1)):
                if m <= k - 2:
                    hit = int(P[m][j] == o)
                    f[f"{tag}_L{m}"] = hit
                    f[f"{tag}_L{m}_w"] = hit * wj
                    f[f"{tag}_L{m}_k{k}"] = hit
        for m in range(k):
            f[f"T_L{m}"] = int(P[m][t] == o)
            f[f"T_L{m}_k{k}"] = int(P[m][t] == o)
        # R1（评审① F6）：相对层特征（他人 k−r 层，r ≥ 2）× w，并与 k 交互
        for tag, j in (("o1", o1), ("o2", o2)):
            wj = S["w"][t][j]
            f[f"w_{tag}_k{k}"] = wj
            for r in range(2, k + 1):
                hit = int(P[k - r][j] == o)
                f[f"{tag}_rel{r}"] = hit
                f[f"{tag}_rel{r}_w"] = hit * wj
                f[f"{tag}_rel{r}_w_k{k}"] = hit * wj
        for r in range(1, k + 1):
            f[f"T_rel{r}"] = int(P[k - r][t] == o)
        rows.append(f)
    return rows


STACK_NAMES = None


STACK_FAMS = ("F0", "S", "S′", "R", "D′", "X")   # R1（评审① F2）：G2 只堆不做「近似求解」的族；G2+ 堆全部，只报告


def feat_stack(X, outs, full=False):
    rows = []
    k = X["spec"]["k"]
    for pos, o in enumerate(X["options"]):
        f = {f"pos{pos}": 1}
        for name, a in outs.items():
            fam = family(name)
            if fam in ("REF", "P", "G", "G+") or (not full and fam not in STACK_FAMS):
                continue
            if a == o:
                f[name] = 1
                f[f"{name}|k{k}"] = 1
        rows.append(f)
    return rows


def text_ctx(X, o):
    S = X["spec"]
    t = S["target"]
    sents = [s for s in X["text"].split("\n")[2:] if o in s]
    s = "｜".join(sents) + "｜k" + str(S["k"])
    s = s.replace(o, "Ｖ")
    for p in S["places"]:
        s = s.replace(p, "Ｐ")
    s = s.replace(t, "Ｔ")
    for n in S["names"]:
        s = s.replace(n, "Ｎ")
    return s


def learned(train, test, kind):
    """在 train（对的列表）上训练逐候选 LR，在 test 上逐候选打分取最高；返回 {(id, tag): 答案}。"""
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.linear_model import LogisticRegression

    def rows(recs):
        R, y, keys = [], [], []
        for r in recs:
            for tag in ("A", "B"):
                X = view(r[tag])
                if kind == "G1":
                    fs = feat_struct(X)
                elif kind == "G2":
                    fs = feat_stack(X, r[tag]["_outs"])
                elif kind == "G2+":
                    fs = feat_stack(X, r[tag]["_outs"], full=True)
                else:
                    fs = [text_ctx(X, o) for o in X["options"]]
                for o, f in zip(X["options"], fs):
                    R.append(f)
                    y.append(int(o == r[tag]["gold"]))
                    keys.append((r["id"], tag, o))
        return R, y, keys

    Rtr, ytr, _ = rows(train)
    Rte, _, kte = rows(test)
    vec = CountVectorizer(analyzer="char", ngram_range=(1, 3)) if kind == "G3" else DictVectorizer()
    Xtr = vec.fit_transform(Rtr)
    Xte = vec.transform(Rte)
    clf = LogisticRegression(C=1.0, max_iter=3000)
    clf.fit(Xtr, ytr)
    sc = clf.decision_function(Xte)
    best = {}
    for (i, tag, o), s in zip(kte, sc):
        if (i, tag) not in best or s > best[(i, tag)][1]:
            best[(i, tag)] = (o, s)
    return {key: v[0] for key, v in best.items()}


def learned_all(dev, val):
    """G 族两种口径：dev 上 GroupKFold(5)（判 dev）；dev 训 → val 测（判 val）。"""
    from sklearn.model_selection import GroupKFold
    res = {"dev": defaultdict(dict), "val": defaultdict(dict)}
    for kind, name in (("G1", "G1·结构LR"), ("G2", "G2·规则输出堆叠LR"), ("G3", "G3·邻字LR"),
                       ("G2+", "G2+·全规则堆叠LR(只报告)")):
        gkf = GroupKFold(n_splits=5)
        idx = list(range(len(dev)))
        groups = [r["id"] for r in dev]
        for tr, te in gkf.split(idx, groups=groups):
            pred = learned([dev[i] for i in tr], [dev[i] for i in te], kind)
            for (i, tag), a in pred.items():
                res["dev"][(i, tag)][name] = a
        pred = learned(dev, val, kind)
        for (i, tag), a in pred.items():
            res["val"][(i, tag)][name] = a
    return res


# ───────────────────────── 事后族 P（评审②） ─────────────────────────
def post_rules():
    p = ROOT / "[internal task record, unpublished]"
    if not p.exists():
        return {}
    spec = importlib.util.spec_from_file_location("r2_rules", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return {f"P·{k}": v for k, v in m.RULES.items()}


# ───────────────────────── 主流程 ─────────────────────────
def score_split(recs, extra=None, post=None):
    for r in recs:
        for tag in ("A", "B"):
            X = view(r[tag])
            outs = RL.run_all_rules(X)
            for name, f in (post or {}).items():
                try:
                    a = f(X)
                except Exception:
                    a = None
                outs[name] = a if a in X["options"] else X["options"][0]
            r[tag]["_outs"] = outs
    return recs


def family(name):
    if name.startswith("REF"):
        return "REF"
    if name.startswith("F0"):
        return "F0"
    if name.startswith("D′"):
        return "D′"
    if name.startswith("G2+"):
        return "G+"
    if name.startswith("G"):
        return "G"
    return name.split("·")[0].split("-")[0]


def tabulate(recs, split, noop=None):
    names = list(recs[0]["A"]["_outs"].keys())
    out = {}
    for k in KS:
        rs = [r for r in recs if r["k"] == k]
        n = len(rs)
        unif = sum((1 / len(r["A"]["options"])) * (1 / len(r["B"]["options"])) for r in rs) / max(n, 1)
        # R1（评审① F1）：先验地板——知道「金标 ≠ level-(k−1)」后在剩余选项里均匀猜的成对期望
        def rest(V):
            return len([o for o in V["options"] if o != V["levels"][k - 1]])
        floor = sum(1 / (rest(r["A"]) * rest(r["B"])) for r in rs) / max(n, 1)
        nz = (noop or {}).get(k, {})
        cell = {"n": n, "unif": unif, "floor": floor, "rules": {}, "noop": nz.get("na", []), "emp": nz.get("emp", [])}
        for name in names:
            pa = sum(r["A"]["_outs"][name] == r["A"]["gold"] and r["B"]["_outs"][name] == r["B"]["gold"] for r in rs)
            sa = sum((r[t]["_outs"][name] == r[t]["gold"]) for r in rs for t in ("A", "B"))
            cell["rules"][name] = {"pair": pa, "single": sa}
        b = max([unif, floor] + [cell["rules"][x]["pair"] / max(n, 1) for x in ("F0·选项首个", "F0·只答0层")])
        cell["b"] = b
        out[k] = cell
    return out


def judge(tabs, gated_splits):
    """tabs[split][k] → 击穿清单。G 族只在指定口径判（dev: GroupKFold；val: dev 训 val 测），其余族 dev / val 都判。"""
    breaks, ntest = [], 0
    for split, T in tabs.items():
        for k, cell in T.items():
            n, b = cell["n"], cell["b"]
            h0 = b
            if n == 0:
                continue
            for name, v in cell["rules"].items():
                fam = family(name)
                if fam not in GATED or name in cell["noop"]:
                    continue
                if (fam == "P") != (split in P_SPLITS) and not split.startswith("r"):   # P 只在新种子段判；新种子段只判 P
                    continue
                ntest += 1
                acc = v["pair"] / n
                p = binom_sf(v["pair"], n, h0)
                if acc - b >= MARGIN and p < ALPHA / M_TESTS:
                    breaks.append(dict(split=split, k=k, rule=name, fam=fam, acc=round(acc, 3), b=round(b, 3), p=p,
                                       verdict=k in JUDGE_KS and not (split.startswith(("r1", "r2")) and fam == "D"),
                                       emp_equal=name in cell["emp"]))   # R2：进过门的族该轮只作核对
    assert ntest <= M_TESTS, ntest
    return breaks, ntest


def retention(nper=3000):
    """先验保留率：从生成器先验抽世界（种子 28,000,000+），在全程无并列的世界里 L_k ≠ L_{k−1} 的比例。"""
    res = {}
    for k in KS:
        rng = random.Random(28_000_000 + k)
        clean = keep = 0
        seq = Counter()
        for _ in range(nper):
            S = gen.sample_world(rng, k)
            L = gen.lv(S)
            if L is None:
                continue
            clean += 1
            if L[k] != L[k - 1]:
                keep += 1
                seq[len(set(L))] += 1
        res[k] = dict(sampled=nper, tie_free=clean, keep=keep, rate=round(keep / max(clean, 1), 3),
                      distinct_levels=dict(sorted(seq.items())))
    return res


def noop_table(nper=1000):
    """结构性空操作（readme 5.9；R1 按评审① F7 收紧）：返回〈不适用〉（解析可证等价）的规则该格不计分不判；
    在先验 nper 个合格世界上与完整求解 100% 一致的只标「经验等价」，照常计分。种子 27,000,000 + k。"""
    res = {}
    for k in KS:
        rng = random.Random(27_000_000 + k)
        agree, seen = Counter(), 0
        na = set()
        while seen < nper:
            S = gen.sample_world(rng, k)
            L = gen.lv(S)
            if L is None or L[k] == L[k - 1]:
                continue
            seen += 1
            opts = list(S["avail"][S["target"]])
            rng.shuffle(opts)
            X = dict(spec=S, text=W.render(S, rng.randrange(2**31)), question=W.question(S), options=opts)
            outs = RL.run_all_rules(X)
            for name, a in outs.items():
                if a == RL.NA:
                    na.add(name)
                if a == outs["REF·完整求解"]:
                    agree[name] += 1
        res[k] = dict(na=sorted(na), emp=sorted(n for n, c in agree.items() if c == nper and n not in na
                                                and not n.startswith("REF")))
    return res


def diag(recs):
    """格内诊断：改动角色分布、金标与各低层重合率、选项位置分布、生成尝试数。"""
    d = {}
    for k in KS:
        rs = [r for r in recs if r["k"] == k]
        if not rs:
            continue
        roles = Counter(r["edit_role"] for r in rs)
        eq = {m: sum(r[t]["gold"] == r[t]["levels"][m] for r in rs for t in "AB") / (2 * len(rs)) for m in range(k)}
        pos = Counter(r[t]["options"].index(r[t]["gold"]) for r in rs for t in "AB")
        tries = sorted(r["tries"] for r in rs)
        d[k] = dict(roles=dict(roles.most_common()), gold_eq_level=eq, gold_pos=dict(sorted(pos.items())),
                    tries_median=tries[len(tries) // 2], tries_max=tries[-1])
    return d


def fmt_tables(tabs, breaks, ntest, meta, retent, diags):
    L = ["# exp020 结果表（自动生成，勿手改）", "", f"- 生成：`{meta['cmd']}`", f"- 题集：{meta['files']}",
         f"- 认证作废：{meta['cert']}", f"- 检验数 {ntest} ≤ M={M_TESTS}；击穿口径 acc − b ≥ {MARGIN} 且单侧二项 p < {ALPHA}/{M_TESTS}",
         ""]
    L.append(f"## 击穿清单（进判定：k ∈ {JUDGE_KS}；C 族只进附判）")
    L.append("")
    vb = [x for x in breaks if x["verdict"]]
    if not vb:
        L.append("（无）")
    for x in vb:
        L.append(f"- {x['split']} k={x['k']} {x['rule']}（{x['fam']}）成对 {x['acc']} vs b {x['b']}，p={x['p']:.2e}"
                 + ("〔经验等价〕" if x["emp_equal"] else ""))
    L.append("")
    L.append("## 击穿（只报告：k = 1、2）")
    L.append("")
    for x in breaks:
        if not x["verdict"]:
            L.append(f"- {x['split']} k={x['k']} {x['rule']}（{x['fam']}）成对 {x['acc']} vs b {x['b']}")
    L.append("")
    for split, T in tabs.items():
        L.append(f"## {split}：逐格各族最强（成对准确率）")
        L.append("")
        fams = ["F0", "D", "D′", "R", "G", "G+", "S", "S′", "X", "C", "P", "REF"]
        L.append("| k | n | b(地板) | " + " | ".join(fams) + " |")
        L.append("|---|---|---|" + "---|" * len(fams))
        for k, cell in T.items():
            n = cell["n"]
            if n == 0:
                continue
            row = [str(k), str(n), f"{cell['b']:.3f}({cell['floor']:.3f})"]
            for fam in fams:
                cand = [(v["pair"] / n, name) for name, v in cell["rules"].items()
                        if family(name) == fam and name not in cell["noop"]]
                if not cand:
                    row.append("—")
                    continue
                a, nm = max(cand)
                row.append(f"{a:.2f} {nm.split('·', 1)[-1]}")
            L.append("| " + " | ".join(row) + " |")
        L.append("")
    L.append("## 全部规则逐格（成对 / 单题，dev | val）")
    L.append("")
    names = list(next(iter(tabs.values()))[1]["rules"].keys())
    L.append("| 规则 | " + " | ".join(f"k{k}" for k in KS) + " |")
    L.append("|---|" + "---|" * len(KS))
    for name in names:
        cells = []
        for k in KS:
            parts = []
            for split, T in tabs.items():
                c = T[k]
                v = c["rules"].get(name)
                if v is None or name in c["noop"] or c["n"] == 0:
                    parts.append("—")
                    continue
                lo, hi = wilson(v["pair"], c["n"])
                parts.append(f"{v['pair'] / c['n']:.2f}[{lo:.2f},{hi:.2f}] / {v['single'] / (2 * c['n']):.2f}")
            cells.append(" \\| ".join(parts))
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    L.append("")
    L.append("## 结构性空操作（〈不适用〉，该格不计分不判）与经验等价（照常计分）")
    L.append("")
    for k in KS:
        c0 = next(iter(tabs.values()))[k]
        L.append(f"- k={k} 不适用：" + "、".join(c0["noop"]))
        L.append(f"- k={k} 经验等价：" + ("、".join(c0["emp"]) or "无"))
    L.append(f"- 构造性零（k ≥ 2 成对必为 0，不计入覆盖面）：" + "、".join(RL.CONSTRUCTIVE_ZERO))
    L.append("")
    L.append("## 先验保留率（L_k ≠ L_{k−1}，无并列世界中）")
    L.append("")
    for k, v in retent.items():
        L.append(f"- k={k}：{v}")
    L.append("")
    L.append("## 格内诊断")
    L.append("")
    for split, d in diags.items():
        for k, v in d.items():
            L.append(f"- {split} k={k}：{json.dumps(v, ensure_ascii=False)}")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--smoke")
    ap.add_argument("--post", action="store_true")
    ap.add_argument("--tag", default="")
    ap.add_argument("--round", type=int, default=0, help="生成器修订轮次（readme 修订 R2）")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    post = post_rules() if a.post else {}
    if a.smoke or a.pilot:
        p = Path(a.smoke) if a.smoke else ensure("pilot", PER["pilot"])
        splits = {("smoke" if a.smoke else "pilot"): p}
    elif a.round:
        splits = {f"r{a.round}{s}": ensure(f"r{a.round}{s}", PER[f"r{a.round}{s}"], ROUND_GEN[a.round])
                  for s in ("dev", "val")}
    else:
        splits = {s: ensure(s, PER[s]) for s in (("dev", "val") + (P_SPLITS if a.post else ()))}
    data, cert_log = {}, {}
    for s, p in splits.items():
        recs = load(p)
        bad = [(r["id"], b) for r in recs if (b := cert.certify(r))]
        cert_log[s] = dict(pairs=len(recs), fail=len(bad), detail=bad[:20])
        ids = {i for i, _ in bad}
        data[s] = score_split([r for r in recs if r["id"] not in ids], post=post)
    sd, sv = next((d, v) for d, v in (("dev", "val"), ("r1dev", "r1val"), ("r2dev", "r2val"), ("x", "x"))
                  if d in data or d == "x")
    if sd in data:
        lr = learned_all(data[sd], data[sv])
        lr = {sd: lr["dev"], sv: lr["val"]}
        for s in (sd, sv):
            for r in data[s]:
                for tag in ("A", "B"):
                    r[tag]["_outs"].update(lr[s][(r["id"], tag)])
    noop = noop_table()
    tabs = {s: tabulate(recs, s, noop) for s, recs in data.items()}
    breaks, ntest = judge(tabs, list(data))
    retent = retention()
    diags = {s: diag(recs) for s, recs in data.items()}
    meta = dict(cmd="PYTHONHASHSEED=0 uv run --with scikit-learn python _build/levelk/run_all.py "
                    + " ".join(x for x in sys.argv[1:]),
                files=", ".join(f"{s}.jsonl {sha8(p)}" for s, p in splits.items()),
                cert=json.dumps({s: {kk: v for kk, v in c.items() if kk != 'detail'} for s, c in cert_log.items()},
                                ensure_ascii=False))
    md = fmt_tables(tabs, breaks, ntest, meta, retent, diags)
    suffix = "_pilot" if a.pilot else ("_smoke" if a.smoke else (f"_r{a.round}" if a.round else ""))
    suffix += a.tag
    (HERE / f"tables{suffix}.md").write_text(md)
    (OUT / f"tables{suffix}.json").write_text(json.dumps(dict(tabs={s: {str(k): v for k, v in T.items()} for s, T in tabs.items()},
                                                                breaks=breaks, ntest=ntest, retention=retent, diag=diags,
                                                                cert=cert_log), ensure_ascii=False, indent=1, default=str))
    print(f"breaks={len(breaks)} ntest={ntest} cert={meta['cert']} files={meta['files']}")
    for x in breaks[:40]:
        print(x)


if __name__ == "__main__":
    main()
