"""exp013 主跑：Q1 表、Q2 表、事后描述。判定规则见 docs/experiments/exp013-effective-order-recert/readme.md 四（冻结）。
用法：python run_recert.py [--out _build/recert/out]    纯本地、无模型、无花费。"""
import collections, contextlib, importlib.util, io, itertools, json, math, os, runpy, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent
sys.path.insert(0, str(HERE))
import certify  # noqa: E402

Z = 1.959964
MIN_N = 5      # 可判格的最小通过对数（readme 四）
LINE = 0.40    # 击穿线（任务单：> .40）


def wilson(k, n):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n; d = 1 + Z * Z / n; c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def load_mod(name, path, replay=None):
    if replay is not None:
        sys.modules["replay"] = replay   # 规则模块 `import replay` 要拿到对应题面的 replay
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


# ───────── 载入三个题集，统一成「对」 ─────────
def load_pairs():
    pairs = []
    by = collections.defaultdict(dict)
    for l in open(BUILD / "order" / "items.jsonl"):
        it = json.loads(l)
        if it["qkind"] == "main":
            by[it["pair_id"]][it["version"]] = it
    for pid, d in by.items():
        chain = d["x"]["question"].replace("现在在哪里？", "").split("以为")[:-1]
        sides = {}
        for v in "xy":
            it = d[v]
            sides[v] = dict(story=it["story"], gold=it["options"][it["gold_idx"]], opts=it["options"], cert=certify.certify_order(it["story"], chain), key=it["key"])
        pairs.append(dict(corpus="exp010", k=len(chain), group=f"{len(chain)}阶", block=d["x"]["block"], pair_id=pid, chain=chain, x=sides["x"], y=sides["y"]))
    for p in json.load(open(BUILD / "trueorder" / "val" / "samples.json")):
        sides = {v: dict(story=p[v]["story"], gold=p[v]["gold"], opts=p[v]["opts"], cert=certify.certify_trueorder(p[v]["story"], p["chain"])) for v in "xy"}
        pairs.append(dict(corpus="exp011val", k=p["n"], group=f"{p['n']}阶", block="val", pair_id=p["pair_id"], chain=p["chain"], x=sides["x"], y=sides["y"]))
    byh = collections.defaultdict(dict)
    for l in open(BUILD / "hard" / "items.jsonl"):
        it = json.loads(l)
        if it["axis"] == "h1" and it["qkind"] == "belief":
            byh[it["pair_id"]][it["version"]] = it
    for pid, d in byh.items():
        sides = {v: dict(story=d[v]["story"], gold=d[v]["answer"], opts=d[v]["options"], item=d[v],
                         cert=certify.certify_hard(d[v]["story"], d[v]["chain"], d[v]["obj"], d[v]["chars"])) for v in "xy"}
        pairs.append(dict(corpus="exp005h1", k=len(d["x"]["chain"]), group=f"L{d['x']['level']}(k={len(d['x']['chain'])})", block="h1", pair_id=pid, chain=d["x"]["chain"], x=sides["x"], y=sides["y"]))
    for p in pairs:
        cs = (p["x"]["cert"], p["y"]["cert"])
        p["full"] = all(c["full"] for c in cs)
        p["strict"] = p["full"] and not any(c["coincide_prefix"] or c["coincide_reality"] for c in cs)
    return pairs


# ───────── Q1 ─────────
def q1(pairs):
    rows = []
    cells = collections.defaultdict(list)
    for p in pairs:
        cells[(p["corpus"], p["k"], p["group"])].append(p)
    for (corpus, k, group), ps in sorted(cells.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
        n = len(ps)
        rd = collections.Counter(); items_full = 0; no_sup = 0
        for p in ps:
            for v in "xy":
                c = p[v]["cert"]
                rd[c["r"]] += 1; items_full += c["full"]; no_sup += c["no_support"]
        nf = sum(p["full"] for p in ps); ns = sum(p["strict"] for p in ps)
        lo, hi = wilson(nf, n)
        rows.append(dict(corpus=corpus, k=k, group=group, pairs=n, full_pairs=nf, full_rate=nf / n, wilson=[lo, hi],
                         items=2 * n, full_items=items_full, strict_pairs=ns, r_dist_items={r: rd[r] for r in sorted(rd)}, no_support=no_sup))
    return rows


# ───────── Q2 ─────────
def one_perm(f, story, chain, opts, gold, errs, name):
    acc = 0.0
    P = list(itertools.permutations(opts))
    for o in P:
        try:
            a = f(story, chain, list(o))
        except Exception:
            a = None; errs[name] += 1
        acc += 1.0 if a == gold else (1.0 / len(o) if a not in o else 0.0)
    return acc / len(P)


def rule_scores(pairs):
    """返回 {规则名: {pair 下标: 该对的成对得分}}，只对能解析该题面的规则、该题集的对。"""
    out = collections.defaultdict(dict)
    errs = collections.Counter()
    # —— exp010：order-reduce R + gates 基线
    order_replay = certify._order_mod()
    sys.modules["replay"] = order_replay
    sys.path.insert(0, str(BUILD / "order"))
    cwd = os.getcwd()
    os.chdir(BUILD / "order-reduce")
    with contextlib.redirect_stdout(io.StringIO()):
        R = runpy.run_path(str(BUILD / "order-reduce" / "reduce.py"))["R"]
    os.chdir(cwd)
    gates = load_mod("recert_gates", BUILD / "order" / "gates.py", order_replay)
    lad = collections.defaultdict(dict)   # (pair_id, ver) -> {k: gold}
    for l in open(BUILD / "order" / "items.jsonl"):
        it = json.loads(l)
        if it["qkind"].startswith("lad"):
            lad[(it["pair_id"], it["version"])][int(it["qkind"][3:])] = it["options"][it["gold_idx"]]
    for i, p in enumerate(pairs):
        if p["corpus"] != "exp010":
            continue
        ok = all(R(p[v]["story"], p["chain"]) == p[v]["gold"] for v in "xy")
        out["order-reduce:R"][i] = 1.0 if ok else 0.0
        n = p["k"]
        def side(v):
            s = p[v]["story"]
            return dict(story=s, gold=p[v]["gold"], gold_nm1=order_replay.gold(s, p["chain"][1:]), reality=order_replay.reality(s),
                        ladder=[dict(k=k, gold=lad[(p["pair_id"], v)][k]) for k in range(1, n)])
        gp = dict(n=n, opts=p["x"]["opts"], ctx=dict(xs=p["chain"], locs=p["x"]["opts"]), x=side("x"), y=side("y"))
        for name, val in gates.baselines([gp]).items():
            out[f"gates:{name}"][i] = val
    # —— exp005 h1：reduce_explicit.rule
    os.chdir(BUILD)
    with contextlib.redirect_stdout(io.StringIO()):
        rule = runpy.run_path(str(BUILD / "order-reduce" / "reduce_explicit.py"))["rule"]
    os.chdir(cwd)
    for i, p in enumerate(pairs):
        if p["corpus"] == "exp005h1":
            out["order-reduce:explicit"][i] = 1.0 if all(rule(p[v]["item"]) == p[v]["gold"] for v in "xy") else 0.0
    # —— exp011 新验证集：r4g / r4d（val_eval 口径）
    true_replay = certify._true_mod()
    sys.modules["replay"] = true_replay
    sys.path.insert(0, str(BUILD / "trueorder"))
    mods = [load_mod("recert_r4g", BUILD / "trueorder" / "rules_r4g.py", true_replay), load_mod("recert_r4d", BUILD / "trueorder" / "rules_r4d.py", true_replay)]
    for m in mods:
        for name, f in m.RULES.items():
            for i, p in enumerate(pairs):
                if p["corpus"] == "exp011val":
                    out[f"{m.__name__.replace('recert_', '')}:{name}"][i] = (
                        one_perm(f, p["x"]["story"], p["chain"], p["x"]["opts"], p["x"]["gold"], errs, name)
                        * one_perm(f, p["y"]["story"], p["chain"], p["y"]["opts"], p["y"]["gold"], errs, name))
    return out, errs


def q2(pairs, scores):
    rows = []
    for mode in ("full", "strict"):
        for rule, d in sorted(scores.items()):
            cells = collections.defaultdict(list)
            for i, sc in d.items():
                if pairs[i][mode]:
                    cells[(pairs[i]["corpus"], pairs[i]["k"], pairs[i]["group"])].append(sc)
            corp = {pairs[i]["corpus"] for i in d}
            for corpus in corp:
                for (c, k, g) in sorted({(pp["corpus"], pp["k"], pp["group"]) for pp in pairs if pp["corpus"] == corpus}):
                    v = cells.get((c, k, g), [])
                    n = len(v); acc = sum(v) / n if n else float("nan")
                    lo, hi = wilson(sum(v), n) if n else (float("nan"),) * 2
                    judgeable = n >= MIN_N
                    rows.append(dict(mode=mode, rule=rule, corpus=c, k=k, group=g, n_c=n, acc=acc, wilson=[lo, hi], judgeable=judgeable,
                                     broken=bool(judgeable and acc > LINE), hint_small_n=bool((not judgeable) and n > 0 and acc > LINE)))
    return rows


def verdict(rows, mode):
    r = [x for x in rows if x["mode"] == mode]
    j = [x for x in r if x["judgeable"]]
    if not j:
        return "不可判（认证后无足够剩余题：没有任何格 n_c ≥ 5）"
    if any(x["broken"] for x in j):
        return "认证不足以单独当门（至少一格被规则击穿）"
    return "本题集上未见击穿（限定于所列规则与题集；不等于认证足够）"


# ───────── 事后描述：flash/opus 已有答案在认证通过对上的成对准确率（exp010） ─────────
def posthoc(pairs):
    items = {}
    for l in open(BUILD / "order" / "items.jsonl"):
        it = json.loads(l); items[it["key"]] = it
    out = []
    for model in ("flash", "opus"):
        raw = {}
        for l in open(BUILD / "order" / "raw" / f"{model}.jsonl"):
            r = json.loads(l)
            if r.get("status") == "ok":
                raw[r["key"]] = r
        cells = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
        for p in pairs:
            if p["corpus"] != "exp010":
                continue
            ok = []
            for v in "xy":
                r = raw.get(p[v]["key"])
                ok.append(None if r is None else r["parsed"] == items[p[v]["key"]]["gold_idx"])
            if None in ok:
                continue
            for label, sel in (("全体", True), ("认证通过(full)", p["full"]), ("未通过", not p["full"]), ("strict", p["strict"])):
                if sel:
                    c = cells[p["k"]][label]; c[1] += 1; c[0] += ok[0] and ok[1]
        for k in sorted(cells):
            out.append(dict(model=model, k=k, **{lab: f"{c[0]}/{c[1]}" for lab, c in cells[k].items()}))
    return out


def fmt_md(q1rows, q2rows, ph, errs, verd):
    L = ["# exp013 结果（由 run_recert.py 生成）", "", "## Q1 剩多少真题", "",
         "| 题集 | 阶 | 对数 | 满阶对 | 比例 [Wilson95] | 题级满阶 | strict 对 | r 分布(题级) | no_support |", "|---|---|---|---|---|---|---|---|---|"]
    for r in q1rows:
        L.append(f"| {r['corpus']} | {r['group']} | {r['pairs']} | {r['full_pairs']} | {r['full_rate']:.2f} [{r['wilson'][0]:.2f},{r['wilson'][1]:.2f}] | {r['full_items']}/{r['items']} | {r['strict_pairs']} | {r['r_dist_items']} | {r['no_support']} |")
    L += ["", "## Q2 认证够不够当门（成对准确率；n_c<5 不判）", ""]
    for mode in ("full", "strict"):
        L += [f"### 口径：{'主口径（两版 r=k）' if mode == 'full' else '次要口径 strict（再无答案巧合）'}　总判：{verd[mode]}", "",
              "| 规则 | 题集 | 阶 | n_c | 成对准确率 [Wilson95] | 可判 | 击穿 |", "|---|---|---|---|---|---|---|"]
        for r in q2rows:
            if r["mode"] == mode and r["n_c"] > 0:
                L.append(f"| {r['rule']} | {r['corpus']} | {r['group']} | {r['n_c']} | {r['acc']:.3f} [{r['wilson'][0]:.2f},{r['wilson'][1]:.2f}] | {'是' if r['judgeable'] else '否'} | {'击穿' if r['broken'] else ('(小n>.40)' if r['hint_small_n'] else '')} |")
        L.append("")
    L += ["规则异常计数（r4 规则，按 val_eval 口径异常记 1/选项数）：" + json.dumps(dict(errs), ensure_ascii=False), "",
          "## 事后描述（不进结论）：exp010 已有模型答案在认证子集上的成对准确率", "", "| 模型 | 阶 | 全体 | 认证通过(full) | 未通过 | strict |", "|---|---|---|---|---|---|"]
    for r in ph:
        L.append(f"| {r['model']} | {r['k']} | {r.get('全体', '—')} | {r.get('认证通过(full)', '—')} | {r.get('未通过', '—')} | {r.get('strict', '—')} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE / "out"
    out.mkdir(parents=True, exist_ok=True)
    pairs = load_pairs()
    q1rows = q1(pairs)
    scores, errs = rule_scores(pairs)
    q2rows = q2(pairs, scores)
    verd = {m: verdict(q2rows, m) for m in ("full", "strict")}
    ph = posthoc(pairs)
    json.dump(dict(q1=q1rows, q2=q2rows, verdict=verd, posthoc=ph, rule_errors=dict(errs)), open(out / "results.json", "w"), ensure_ascii=False, indent=1)
    json.dump([dict(corpus=p["corpus"], k=p["k"], group=p["group"], block=p["block"], pair_id=p["pair_id"], full=p["full"], strict=p["strict"],
                    **{v: dict(s=p[v]["cert"]["s"], r=p[v]["cert"]["r"], locs=p[v]["cert"]["locs"], coincide_prefix=p[v]["cert"]["coincide_prefix"], coincide_reality=p[v]["cert"]["coincide_reality"]) for v in "xy"}) for p in pairs],
              open(out / "pairs.json", "w"), ensure_ascii=False, indent=1)
    (out / "results.md").write_text(fmt_md(q1rows, q2rows, ph, errs, verd))
    print(f"wrote {out}/results.md, results.json, pairs.json")
