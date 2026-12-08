import sys, time
from multiprocessing import Pool
import pool as P
if __name__ == "__main__":
    n, k, steps = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    t = time.time()
    with Pool(12) as pl:
        res = pl.starmap(P.climb, [(n, 123_000 + s, steps) for s in range(k)])
    print(n, "ok", sum(r is not None for r in res), "/", k, f"{time.time()-t:.0f}s")
