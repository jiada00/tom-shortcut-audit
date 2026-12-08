import sys, random, collections
import gen, core, replay, rules, search
def drop_one(st, ch, g):
    return [i for i in range(len(ch)) if replay.gold(st, ch[:i]+ch[i+1:]) == g]
n=int(sys.argv[1]); C=collections.Counter()
for s in range(int(sys.argv[2])):
    rng=random.Random(s); scene,objs,pool=rng.choice(gen.SCENES); names=rng.sample(gen.NAMES,n+1)
    z,A=names[0],names[1:]; locs=rng.sample(pool,4); k=rng.randint(1,n-1)
    ctx=dict(scene=scene,obj=objs[0],locs=locs,cast=names,z=z,chain=A,extras=[])
    ev=search.legalize(core.core(rng,n,k,z,A,locs),names,z,locs)
    if ev is None: C["illegal"]+=1; continue
    for v,e in zip("xy",search.versions(ev)):
        st=gen.render(e,ctx); r=replay.simulate(st,A); g=r["loc"][n]
        bad=[nm for nm,f in rules.gate_rules(n).items() if f(st,A,[locs[0],locs[1]])==g]
        print(s,k,v,g,"sup",r["support"][1:],"drop",drop_one(st,A,g),bad)
