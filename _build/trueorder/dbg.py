import sys, random, collections
import search as S
n=int(sys.argv[1]); C=collections.Counter()
for seed in range(int(sys.argv[2])):
    rng=random.Random(seed); ev,ctx,people=S.init_core(rng,n); movers=ctx["chain"]+ctx["extras"]
    best,ok,why=S.score(ev,ctx,people)
    for step in range(6000):
        if ok: break
        c=S.mutate(rng,ev,people,movers,ctx)
        if c is None or len(c)>12*n+14: continue
        sc,o2,w2=S.score(c,ctx,people)
        import math
        if len(c)<3*n+3: continue
        if sc>=best or rng.random()<math.exp((sc-best)/(2.0*(1-step/6000)+0.05)): ev,best,ok,why=c,sc,o2,w2
    print(seed, ok, round(best,1), len(ev), why); C.update(set(why))
print(C)
