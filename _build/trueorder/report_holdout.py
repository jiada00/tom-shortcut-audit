"""留出报告：pool/holdout_p{n}.json 锁定的种子（挑选时排除），在冻结后的 GATE 上算每条规则的全集均值。门冻结后只跑一次，结果写进 report。
用法：python report_holdout.py out.json"""
import sys, json, os
import build_set, rules
out = {}
for n in (3, 4, 5, 6):
    hp = f"pool/holdout_p{n}.json"
    if not os.path.exists(hp): continue
    hold = set(json.load(open(hp)))
    cs = [c for c in map(json.loads, open(f"pool/p{n}.jsonl")) if c["seed"] in hold]
    ps = [build_set.make_pair(c, f"H{n}-{i:02d}", True) for i, c in enumerate(cs)]
    acc = rules.pair_acc(build_set.gate_rows(ps))
    top = sorted(acc.items(), key=lambda kv: -kv[1])[:10]
    out[n] = dict(pairs=len(ps), over_40=sum(v > .40 for v in acc.values()), top=top,
                  solved_by_any=sum(rules.solved_by_any(dict(n=n, chain=p["chain"], x=p["x"], y=p["y"])) for p in ps) / max(1, len(ps)))
    print(n, out[n]["pairs"], out[n]["over_40"], top[:3])
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
