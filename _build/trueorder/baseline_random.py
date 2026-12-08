"""对照：未经搜索的纯随机候选对（gen.candidate，只要求两版 n 阶金标不同、前缀与现实两版相同）上，各非递归规则的成对准确率。
用法：python baseline_random.py out.json"""
import sys, json
import gen, rules
out = {}
for n in (3, 4, 5, 6):
    ps, s = [], 0
    while len(ps) < 200 and s < 200000:
        c = gen.candidate(n, 9_000_000 + 1000 * n + s); s += 1
        if not c: continue
        gx, gy = c["x"]["golds"], c["y"]["golds"]
        if gx[n] == gy[n] or gx[:n] != gy[:n]: continue
        ps.append(dict(n=n, chain=c["ctx"]["chain"],                        x=dict(story=c["x"]["story"], gold=gx[n]), y=dict(story=c["y"]["story"], gold=gy[n])))
    acc = rules.pair_acc(ps)
    anyr = sum(rules.solved_by_any(p) for p in ps) / len(ps)
    out[n] = dict(pairs=len(ps), tried=s, any_rule_solves=anyr, top=sorted(acc.items(), key=lambda kv: -kv[1])[:8])
    print(n, out[n])
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
