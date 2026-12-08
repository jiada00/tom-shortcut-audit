import sys, random, math, collections
from multiprocessing import Pool
import search as S
def run(n, seed, steps=3000):
    rng = random.Random(seed); ev, ctx, people = S.init_core(rng, n)
    for _ in range(rng.randint(1, 4)):
        c = S.mutate(rng, ev, people, ctx["chain"], ctx)
        if c is not None: ev = c
    best, ok, why = S.score(ev, ctx, people)
    for step in range(steps):
        if ok: break
        c = S.mutate(rng, ev, people, ctx["chain"], ctx)
        if c is None or len(c) > 12*n+14 or len(c) < 3*n+3: continue
        sc, o2, w2 = S.score(c, ctx, people)
        if sc >= best or rng.random() < math.exp((sc-best)/0.3): ev, best, ok, why = c, sc, o2, w2
    return why
if __name__ == "__main__":
    n, k = int(sys.argv[1]), int(sys.argv[2])
    with Pool(12) as pl: W = pl.starmap(run, [(n, 5000+s) for s in range(k)])
    C = collections.Counter(w for ws in W for w in set(ws)); print(C.most_common()); print([len(set(w)) for w in W])
