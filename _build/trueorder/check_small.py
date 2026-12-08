"""小样本本地门（新规矩 12-01）：对评审包 samples.json 按阶算 GATE 全集均值（含锚点族、flat 族、外审规则），
并逐对查 STRICT（≤ .25）与 solved_by_any。按阶分别评估，不跨阶合并（防混入低阶完整算法）。
用法：python check_small.py review/pkg3/samples.json [out.json]"""
import sys, json, collections
import rules, anchor_cv
S = json.load(open(sys.argv[1]))
out = {}
for n in sorted({s["n"] for s in S}):
    ps = [s for s in S if s["n"] == n]
    acc = rules.pair_acc(ps)
    top = sorted(acc.items(), key=lambda kv: -kv[1])[:8]
    fam = collections.defaultdict(float)
    for k, v in acc.items():
        f = k.split("_")[0]; fam[f] = max(fam[f], v)
    strict_bad = []
    for s in ps:
        for k, f in rules.strict_rules(n).items():
            v = rules.pair_score(f, s["x"]["story"], s["y"]["story"], s["chain"], s["x"]["gold"], s["y"]["gold"])
            if v > rules.STRICT_MAX: strict_bad.append((s["pair_id"], k, round(v, 3)))
    solved = sum(rules.solved_by_any(s) for s in ps) / len(ps)  # 原口径（含锚点族逐对），照报
    G = rules.gate_rules(n); NA = {k: f for k, f in G.items() if not k.startswith("anc_")}
    solved_main = sum(any(rules.pair_score(f, s["x"]["story"], s["y"]["story"], s["chain"], s["x"]["gold"], s["y"]["gold"]) > rules.STRICT_MAX for f in NA.values()) for s in ps) / len(ps)
    cv = anchor_cv.run(ps)
    out[n] = dict(pairs=len(ps), over_40=[(k, round(v, 3)) for k, v in acc.items() if v > .40], top=[(k, round(v, 3)) for k, v in top],
                  family_max={f: round(v, 3) for f, v in fam.items()}, strict_violations=strict_bad, solved_by_any_orig=round(solved, 3),
                  solved_by_any_main=round(solved_main, 3), anchor_cv=cv)
    print(n, len(ps), "over.40:", len(out[n]["over_40"]), "top:", out[n]["top"][:3], "strict_bad:", len(strict_bad), "solved orig/main:", out[n]["solved_by_any_orig"], out[n]["solved_by_any_main"], "anchor_cv:", cv)
by = {n: [s for s in S if s["n"] == n] for n in sorted({s["n"] for s in S})}
if len(by) > 1:
    out["cross"] = anchor_cv.cross(by)
    for r in out["cross"]: print("cross", r)
out["pass"] = all(not v["over_40"] and not v["strict_violations"] and not v["anchor_cv"]["shortcut"] for k, v in out.items() if isinstance(k, int)) and not any(r["shortcut"] for r in out.get("cross", []))
print("PASS" if out["pass"] else "FAIL")
if len(sys.argv) > 2: json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, indent=1)
