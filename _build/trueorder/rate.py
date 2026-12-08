"""各阶出题率：core 起点 + 低温爬山。"""
import sys, time, random, math
import search as S, truecheck, gen
def run(n, seed, steps):
    rng=random.Random(seed); got=S.init_core(rng,n)
    if not got: return None
    ev,ctx,people=got; movers=ctx["chain"]
    best,ok,_=S.score(ev,ctx,people)
    for step in range(steps):
        if ok: break
        c=S.mutate(rng,ev,people,movers,ctx)
        if c is None or len(c)>12*n+14 or len(c)<3*n+3: continue
        sc,o2,_=S.score(c,ctx,people)
        if sc>=best or rng.random()<math.exp((sc-best)/0.3): ev,best,ok=c,sc,o2
    if not ok: return None
    a,b=S.versions(ev)
    return truecheck.pair_fail(gen.render(a,ctx),gen.render(b,ctx),ctx["chain"]), len(ev)
n,k,steps=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3])
t=time.time(); res=[run(n,s,steps) for s in range(k)]
print(n,"ok",sum(r is not None and r[0] is None for r in res),"/",k,"bad_text",[r[0] for r in res if r and r[0]],"lens",[r[1] for r in res if r],f"{time.time()-t:.0f}s")
