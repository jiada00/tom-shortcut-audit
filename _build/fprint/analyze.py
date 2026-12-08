"""exp021 第二阶段分析 v2：模型作答 → 每格（模型条件 × 题型 × 阶）的判定、稳定性、题级一致率、格式敏感性。

用法：python analyze.py [--set set] [--boot 200]   读 out/*.jsonl，写 results.json + results.md
- 一题用全部呈现都跑完的（截断 / 解析不出也算跑完，记格式错误）；logit 读法字母概率质量 < MASS_MIN 也记格式错误。
- 一格完成题数 < 该格应答题数的 75%（logit 40 → 30；开思考 16 → 12）→「未完成」不判。
- 「四类比例 + CI」= 按题整簇自助 boot 次的判定类别分布（readme §四.5）；另报众数标签及其占比。
- 骨架一致性（评审① P1-7）：格内有多种骨架（il）时，按骨架分组报最优策略（只报，不改判）。
- 阈值敏感性（评审① P2-3）：TAU ∈ {ln10, ln50}、EPS_MAX = .30 下重判，判定变了就记下。
- 格式敏感性：格式错误的呈现分别按 TRUE 的方案补、按最优捷径的方案补，再判一次；三者不一致标「格式敏感」。
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

import classify as C

HERE = Path(__file__).resolve().parent
MASS_MIN = 0.5
DONE_FRAC = 0.75


def fill(cell, ans, s):
    m = cell.S.index(s)
    out = []
    for i, row in enumerate(ans):
        pl = max(cell.plans[i][m], key=lambda x: x[0])[1]
        out.append([a if a is not None else cell.pres[i][p][1].index(pl[p]) for p, a in enumerate(row)])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="set")
    ap.add_argument("--boot", type=int, default=200)
    a = ap.parse_args()
    items = {}
    for l in open(HERE / a.set / "diag.jsonl"):
        it = json.loads(l)
        items[it["uid"]] = it
    meta = json.load(open(HERE / a.set / "strategies.json"))
    res, rows = {}, []
    for fp in sorted((HERE / "out").glob("*.jsonl")):
        recs = [json.loads(l) for l in open(fp)]
        cond = fp.stem
        think = cond.endswith("_think")
        by = defaultdict(lambda: defaultdict(dict))
        for r in recs:
            by[r["key"]][r["base"]][r["pres"]] = r
        for key in sorted(meta):
            S = meta[key]["strategies"]
            want = meta[key]["think_uids"] if think else [u for u, it in items.items() if it["key"] == key]
            its, ans, mass = [], [], []
            for u in sorted(want):
                it = items[u]
                tags = [t for t, _ in C.presentations(it)]
                d = by[key].get(u, {})
                if not all(t in d for t in tags):
                    continue
                row = []
                for t in tags:
                    r = d[t]
                    pk = r["pick"]
                    if "letter_mass" in r:
                        mass.append(r["letter_mass"])
                        if r["letter_mass"] < MASS_MIN:
                            pk = None
                    row.append(pk)
                its.append(it)
                ans.append(row)
            flat = [x for row in ans for x in row]
            nrec = sum(len(by[key].get(u, {})) for u in want)
            acc = sum(by[key][it["uid"]][t]["correct"] for it in its for t, _ in C.presentations(it)) / max(1, len(flat))
            cell = dict(cond=cond, key=key, n=len(its), want=len(want), acc=round(acc, 3),
                        fmt=round(sum(x is None for x in flat) / max(1, len(flat)), 3),
                        mass_med=round(sorted(mass)[len(mass) // 2], 3) if mass else None, n_rec=nrec)
            if len(its) < DONE_FRAC * len(want):
                cell.update(cat="未完成", verdict=f"未完成（{len(its)}/{len(want)}）")
            else:
                cl = C.Cell(its, S)
                v = C.classify(cl, ans)
                dist, mode, share = C.stability(cl, ans, n_boot=a.boot)
                ag = C.agreement(cl, ans)
                sens = {}
                if cell["fmt"] > 0:
                    ll = v.get("ll")
                    if ll is None:   # 格式错误 > FMT_MAX 时 classify 不拟合；临时放开门槛只为挑「最优捷径」来补
                        old, C.FMT_MAX = C.FMT_MAX, 1.0
                        ll = C.classify(cl, ans, with_mix=False)["ll"]
                        C.FMT_MAX = old
                    sc = [s for s in sorted(ll, key=lambda s: -ll[s]) if s != C.TRUE][0]
                    sens = {"补TRUE": C.classify(cl, fill(cl, ans, C.TRUE))["verdict"],
                            f"补{sc}": C.classify(cl, fill(cl, ans, sc))["verdict"]}
                subs = sorted({it["sub"] for it in its})
                by_sub = {}
                if len(subs) > 1:
                    for sb in subs:
                        ix = [i for i, it in enumerate(its) if it["sub"] == sb]
                        vv = C.classify(C.Cell([its[i] for i in ix], S), [ans[i] for i in ix], with_mix=False)
                        by_sub[sb] = dict(n=len(ix), best=vv.get("best"), verdict=vv["verdict"])
                thr = {}
                for name, kw in (("TAU=ln10", dict(TAU=math.log(10))), ("TAU=ln50", dict(TAU=math.log(50))),
                                 ("EPS_MAX=.30", dict(EPS_MAX=0.30))):
                    old = {k: getattr(C, k) for k in kw}
                    for k, x in kw.items():
                        setattr(C, k, x)
                    thr[name] = C.classify(cl, ans)["verdict"]
                    for k, x in old.items():
                        setattr(C, k, x)
                cell.update(by_sub=by_sub, thr_sens={k: x for k, x in thr.items() if x != v["verdict"]})
                cell.update(cat=v["cat"], verdict=v["verdict"], sub=v.get("sub"),
                            detail={k: v[k] for k in v if k not in ("ll",)}, ll=v.get("ll"),
                            stab=dict(dist=dist, mode=mode, share=share), agree=ag, fmt_sens=sens,
                            fmt_sensitive=bool(sens) and len({v["verdict"], *sens.values()}) > 1)
            res[f"{cond}|{key}"] = cell
            rows.append(cell)
            print(cond, key, cell["n"], cell["acc"], cell["fmt"], cell["verdict"], flush=True)
    json.dump(res, open(HERE / "results.json", "w"), ensure_ascii=False, indent=1, default=float)
    L = ["| 条件 | 格 | 题 | 正确率 | 格式错 | 判定 | ε̂/δ̂/ρ̂ | 自助：真推理 / 捷径 / 混用 / 无法解释 | 众数标签（占比） | 题级：真only / 捷径only / 都 / 都不 | 备注 |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in rows:
        if c["cat"] == "未完成":
            L.append(f"| {c['cond']} | {c['key']} | {c['n']}/{c['want']} | {c['acc']:.2f} | {c['fmt']:.2f} | {c['verdict']} | | | | | |")
            continue
        d, st, ag = c["detail"], c["stab"], c["agree"]
        par = f"{d['eps']:.2f}/{d['delta']:.2f}/{d['rho']:.2f}" if d.get("eps") is not None else ""
        dist = " / ".join(f"{st['dist'].get(k, 0):.2f}" for k in ("真推理", "捷径", "混用", "无法解释"))
        agr = " / ".join(f"{ag[k]:.2f}" for k in ("_真only", "_捷径only", "_都", "_都不"))
        note = "；".join(x for x in [", ".join(d.get("flags", [])), "不稳" if st["share"] < .8 else "",
                                       "格式敏感：" + str(c["fmt_sens"]) if c["fmt_sensitive"] else "",
                                       ("阈值敏感：" + str(c["thr_sens"])) if c["thr_sens"] else "",
                                       ("骨架：" + "，".join(f"{k}→{x['best']}" for k, x in c["by_sub"].items())) if c["by_sub"] else "",
                                       f"字母质量中位 {c['mass_med']:.2f}" if c["mass_med"] is not None else ""] if x)
        L.append(f"| {c['cond']} | {c['key']} | {c['n']}/{c['want']} | {c['acc']:.2f} | {c['fmt']:.2f} | {c['verdict']} | "
                 f"{par} | {dist} | {st['mode']}（{st['share']:.2f}） | {agr} | {note} |")
    (HERE / "results.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
