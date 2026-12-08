import re
p='rules.py'; s=open(p).read()
s=s.replace('''def reversed_chain(st, ch, o):''','''def drop(j):  # 链上去掉第 j 人（跳层）
    return lambda st, ch, o: _sim(st, ch[:j - 1] + ch[j:])["loc"][len(ch) - 1]


def reversed_chain(st, ch, o):''')
s=s.replace('''        R[f"own_{j}"] = own(j)
''','''        R[f"own_{j}"] = own(j)
    for j in range(1, n + 1):
        R[f"drop_{j}"] = drop(j)
''')
open(p,'w').write(s)
p='search.py'; s=open(p).read()
s=s.replace('''    for ev_, L in ((a, La), (b, Lb)):
        st = gen.render(ev_, ctx)
        g = L["golds"][n]
        for name, f in rules.strict_rules(n).items():
            if f(st, chain, None) != g:
                s += 1
            else:
                ok = False; why.append(name)
        if rules.robust_ok(st, chain, g):''','''    sts = [gen.render(ev_, ctx) for ev_ in (a, b)]
    gs = [La["golds"][n], Lb["golds"][n]]
    for name, f in rules.strict_rules(n).items():  # 成对口径：每条规则至少错一版
        hit = [f(st, chain, None) == g for st, g in zip(sts, gs)]
        s += 2 - sum(hit)
        if all(hit):
            ok = False; why.append(name)
    for st, g in zip(sts, gs):
        if rules.robust_ok(st, chain, g):''')
s=s.replace('''def search(n, seed, steps=4000, max_len=None):
    rng = random.Random(seed)
    got = init(rng, n)''','''def init_core(rng, n):
    import core
    scene, objs, pool = rng.choice(gen.SCENES)
    names = rng.sample(gen.NAMES, n + 1)
    z, chain = names[0], names[1:]
    cast = names[:]; rng.shuffle(cast)
    locs = rng.sample(pool, 4)
    ctx = dict(scene=scene, obj=rng.choice(objs), locs=locs, cast=cast, z=z, chain=chain, extras=[])
    ev = legalize(core.core(rng, n, rng.randint(1, n - 1), z, chain, locs), names, z, locs)
    return (ev, ctx, names) if ev else None


def search(n, seed, steps=4000, max_len=None, use_core=True):
    rng = random.Random(seed)
    got = init_core(rng, n) if use_core else init(rng, n)''')
s=s.replace("max_len = max_len or 9 * n + 10","max_len = max_len or 12 * n + 14")
open(p,'w').write(s)
