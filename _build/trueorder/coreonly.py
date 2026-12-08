import sys, random, collections
import search as S
n,k=int(sys.argv[1]),int(sys.argv[2]); C=collections.Counter(); ok=0
for s in range(k):
    rng=random.Random(s); ev,ctx,pp=S.init_core(rng,n); sc,o,w=S.score(ev,ctx,pp); ok+=o; C.update(set(w))
print(n, ok, "/", k, C.most_common())
