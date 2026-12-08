"""回归：作废的 core2 池（pool/old_core2/）上，锚点类规则族与第三轮外审规则必须仍能拿高分（证明新门真的认得旧捷径）。
用法：python check_regress.py [每阶对数]。按阶输出每族最高的全集均值。"""
import sys, json, collections
import build_set, rules
K = int(sys.argv[1]) if len(sys.argv) > 1 else 24
for n in (3, 4, 5):
    cs = [json.loads(l) for l in open(f"pool/old_core2/p{n}.jsonl")][:K]
    ps = []
    for i, c in enumerate(cs):
        p = build_set.make_pair(c, f"O{n}-{i}", True)
        ps.append(dict(n=n, chain=p["chain"], x=p["x"], y=p["y"]))
    acc = rules.pair_acc(ps)
    best = collections.defaultdict(lambda: ("", 0))
    for k, v in acc.items():
        fam = k.split("_")[0]
        if v > best[fam][1]: best[fam] = (k, v)
    print(n, len(ps), {f: (k, round(v, 2)) for f, (k, v) in best.items() if f in ("anc", "r3g", "r3d", "flat")})
