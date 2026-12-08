"""核对：rules_flat.full（S = 全部层）与回放器金标逐层相同。用法：python check_flat.py [条数]。输出不一致条数（应为 0）。"""
import sys, gen, replay, rules_flat
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
bad = tot = 0
for s in range(N):
    n = 3 + s % 4
    c = gen.candidate(n, 5_000_000 + s)
    if not c:
        continue
    for v in "xy":
        st, ch = c[v]["story"], c["ctx"]["chain"]
        r = replay.simulate(st, ch)
        for k in range(1, n + 1):
            tot += 1
            if rules_flat.full(st, ch[:k]) != r["loc"][k]:
                bad += 1
print("full != replay:", bad, "/", tot)
