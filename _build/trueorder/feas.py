import sys, collections, time
import gen, truecheck
n, N = int(sys.argv[1]), int(sys.argv[2])
c = collections.Counter(); t = time.time(); ok = []
for s in range(N):
    p = gen.candidate(n, 10**7 * n + s)
    if not p: c["no_swap"] += 1; continue
    f = truecheck.pair_fail(p["x"]["story"], p["y"]["story"], p["ctx"]["chain"])
    c[f.split(":")[0] if f and not f.startswith("rule") else (f or "OK")] += 1
    if not f: ok.append(s)
print(n, N, f"{time.time()-t:.0f}s", c.most_common(), ok[:5])
