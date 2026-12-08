import sys, collections, time, random
import gen, truecheck
n, N = int(sys.argv[1]), int(sys.argv[2])
c = collections.Counter(); t = time.time()
for s in range(N):
    p = gen.candidate(n, 10**7 * n + s)
    if not p: continue
    f = truecheck.version_fail(p["x"]["story"], p["ctx"]["chain"])
    c[f or "OK"] += 1
print(n, N, f"{time.time()-t:.0f}s", c.most_common(12))
