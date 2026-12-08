"""exp011 判分（复制自 _build/order/judge.py；改：只 flash、归因用 pc2、加单版本准确率与捷径表）。原：exp010 判分：读 items.jsonl + raw/{flash,opus}.jsonl（不含 smoke），出全表、极限描述、归因表、降阶梯错误起点、长度表、捷径表。
用法：python judge.py --items items.jsonl [--raw raw] > out.md    纯函数部分可单测。"""
import argparse, json, math, collections
from pathlib import Path

Z = 1.959964
def wilson(k, n):
    if n == 0: return (float("nan"),) * 2
    p = k / n; d = 1 + Z * Z / n; c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)

def load(raw_path):
    d = {}
    if Path(raw_path).exists():
        for l in open(raw_path):
            r = json.loads(l)
            if r.get("status") == "ok": d[r["key"]] = r
    return d

def correct(items, raw, key):
    r = raw.get(key)
    return None if r is None else (r["parsed"] == items[key]["gold_idx"])  # 解析失败 → parsed None → 计错

def pair_table(items, raw, blocks=("main",), qk="main"):
    """返回 {n: (k, N)}：成对准确率（x、y 两版都对），只统计两版都已跑的对。"""
    pairs = collections.defaultdict(dict)
    for key, it in items.items():
        if it["qkind"] == qk and it["block"] in blocks:
            c = correct(items, raw, key)
            if c is not None: pairs[(it["level"], it["pair_id"])][it["version"]] = c
    out = collections.defaultdict(lambda: [0, 0])
    for (n, pid), v in pairs.items():
        if "x" in v and "y" in v:
            out[n][1] += 1; out[n][0] += v["x"] and v["y"]
    return {n: tuple(v) for n, v in out.items()}

def ctrl_acc(items, raw, qk, blocks=("main",)):
    out = collections.defaultdict(lambda: [0, 0])
    for key, it in items.items():
        if it["qkind"] == qk and it["block"] in blocks:
            c = correct(items, raw, key)
            if c is not None: out[it["level"]][1] += 1; out[it["level"]][0] += c
    return {n: tuple(v) for n, v in out.items()}

def limit(pt, gate_ok, lo_n):
    """从低到高只看控制门放行且有效对 ≥10 的阶；第一个点估计 < .75 的阶 = 开始掉分；其后一个可判阶也 < .75 → 稳定，否则单点下探。"""
    judge = [n for n in sorted(pt) if n >= lo_n and gate_ok.get(n) and pt[n][1] >= 10]
    skipped = [n for n in sorted(pt) if n >= lo_n and n not in judge]
    for i, n in enumerate(judge):
        if pt[n][0] / pt[n][1] < 0.75:
            nxt = judge[i + 1] if i + 1 < len(judge) else None
            if nxt is None: return n, "后面无可判阶（无法判稳不稳）", skipped
            return n, ("稳定掉分" if pt[nxt][0] / pt[nxt][1] < 0.75 else "单点下探，不稳"), skipped
    return None, f"到 {judge[-1] if judge else '?'} 阶未见掉分", skipped

def fmt(k, n):
    if n == 0: return "—"
    lo, hi = wilson(k, n); return f"{k}/{n} = {k/n:.2f} [{lo:.2f}, {hi:.2f}]"

def report(items, rawdir, models=("flash",), opus_anchor=3):
    L = []
    for m in models:
        raw = load(Path(rawdir) / f"{m}.jsonl")
        if not raw: continue
        pt = pair_table(items, raw); rc = ctrl_acc(items, raw, "rc"); pc1 = ctrl_acc(items, raw, "pc1"); pc2 = ctrl_acc(items, raw, "pc2")
        gate_ok = {n: (v[0] / v[1] >= 0.9) for n, v in rc.items() if v[1]}
        L.append(f"\n## {m}：主指标（成对准确率，主池 12 对；解析失败计错）\n\n| 阶 | 成对 [Wilson 95%] | 现实控制 | 感知控制 pc1 | pc2 | 控制门 |\n|---|---|---|---|---|---|")
        for n in sorted(pt):
            L.append(f"| {n} | {fmt(*pt[n])} | {fmt(*rc.get(n,(0,0)))} | {fmt(*pc1.get(n,(0,0)))} | {fmt(*pc2.get(n,(0,0)))} | {'放行' if gate_ok.get(n) else '不可判'} |")
        lo_n = 3
        n_star, kind, skipped = limit(pt, gate_ok, lo_n)
        L.append(f"\n极限描述（{m}，从 {lo_n} 阶找）：开始掉分的阶 = {n_star}；{kind}；跳过/不可判阶：{skipped}")
        if n_star:
            L.append("\n归因（只描述）：" + ("；".join(f"n={n}: pc2 {pc2[n][0]/pc2[n][1]:.2f} → " + ("真实感知推得对、信念链掉" if pc2[n][0] / pc2[n][1] >= 0.9 else "感知也没推对（或兼有）") for n in (n_star,) if n in pc2)))
        sv = ctrl_acc(items, raw, "main")
        L.append("\n单版本主问准确率（主池）：" + "；".join(f"{n}阶 {fmt(*v)}" for n, v in sorted(sv.items())))
        # 24 对加密
        pt24 = pair_table(items, raw, blocks=("main", "spare"))
        L.append("\n24 对（主池+备用池，仅有备用池数据的阶有意义）：" + "；".join(f"{n}阶 {fmt(*v)}" for n, v in sorted(pt24.items()) if v[1] > 12))
        # 长度
        by = collections.defaultdict(list)
        for key, it in items.items():
            if it["qkind"] == "main" and it["block"] == "main" and key in raw: by[it["level"]].append((it["story_chars"], correct(items, raw, key)))
        L.append("\n题面字符数 × 准确率（单版本主问）：" + "；".join(f"{n}阶 平均 {sum(c for c,_ in v)/len(v):.0f} 字 / 准确 {sum(a for _,a in v)}/{len(v)}" for n, v in sorted(by.items())))
        # 降阶梯
        first = collections.defaultdict(collections.Counter)
        stories = collections.defaultdict(dict)
        for key, it in items.items():
            if it["qkind"].startswith("lad") and key in raw:
                stories[(it["level"], it["pair_id"], it["version"])][int(it["qkind"][3:])] = correct(items, raw, key)
        for (n, pid, v), d in stories.items():
            ks = [k for k in sorted(d) if d[k] is False]
            first[n][ks[0] if ks else "无错"] += 1
        if first:
            L.append("\n降阶梯：各阶故事版本的「第一个答错的前缀阶」分布（含备用池故事）\n")
            for n in sorted(first): L.append(f"- {n} 阶：" + "，".join(f"{k}:{c}" for k, c in sorted(first[n].items(), key=lambda t: str(t[0]))))
    return "\n".join(L)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--items", required=True); ap.add_argument("--raw", default="raw"); a = ap.parse_args()
    items = {i["key"]: i for i in map(json.loads, open(a.items))}
    print(report(items, a.raw))
    import rules
    pj = Path(a.items.replace(".jsonl", "_pairs.json"))
    if pj.exists():
        P = json.load(open(pj)); print("\n## 可被非递归规则解掉的比例（GATE 各规则在主池上的成对准确率，取最大；放行线 ≤ .40）\n")
        for n in sorted(P, key=int):
            rows = [dict(n=p["n"], chain=p["chain"], x=p["x"], y=p["y"]) for p in P[n][:12]]
            acc = rules.pair_acc(rows); k = max(acc, key=acc.get)
            anyr = sum(rules.solved_by_any(r) for r in rows) / len(rows)
            print(f"- {n} 阶：最大 {k} {acc[k]:.2f}；任一规则期望成对分 > .25 的对 {anyr:.2f}（4 选项随机基线：单版 .25、成对 .0625）")
    br = Path(a.items).parent / "baseline_random.json"
    if br.exists():
        B = json.load(open(br)); print("\n对照（未经搜索的纯随机成对题）：" + "；".join(f"{n} 阶 任一规则解掉 {v['any_rule_solves']:.2f}（最强 {v['top'][0][0]} {v['top'][0][1]:.2f}）" for n, v in B.items()))
