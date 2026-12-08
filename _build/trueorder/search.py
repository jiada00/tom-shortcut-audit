"""exp011 出题搜索：随机起点 + 爬山。对象是一对 (x, y)：基础事件序列里标一个可交换的相邻对（sw），x/y = 交换前/后（哪个叫 x 随机）。
目标函数逐项奖励「真 n 阶」判定的各条（有效阶支持两两不同、两版金标不同、前缀与现实两版相同、金标 ≠ STRICT 每条规则、语义稳健），
全满即收。金标/支持用账本（gen.ledger），规则用题面文本（rules.py）。最终收题另由 truecheck（文本）+ check_replay（账本=回放）复核。"""
import random
import gen, rules, replay

TP = gen.TP


def legalize(ev, people, z, locs):
    """按状态机删掉非法句；sw 两句非法则返回 None。重算 src，删掉原地挪动。"""
    st = {p: "R" for p in people}
    out, cur = [], None
    for e in ev:
        if e["kind"] == "place":
            if cur is not None:
                continue
            cur = e["dest"]; out.append(e); continue
        if e["kind"] == "move":
            if cur is None or e["dest"] == cur:
                continue
            out.append(dict(e, src=cur)); cur = e["dest"]; continue
        t = TP[e["tid"]]
        if st[e["actor"]] not in t["from"]:
            if e.get("sw"):
                return None
            continue
        if t["to"]:
            st[e["actor"]] = t["to"]
        out.append(e)
    if not out or out[0]["kind"] != "place" or out[-1]["kind"] != "move":
        return None
    sw = [i for i, e in enumerate(out) if e.get("sw")]
    if len(sw) != 2 or sw[1] != sw[0] + 1:
        return None
    return out


def versions(ev):
    i = next(k for k, e in enumerate(ev) if e.get("sw"))
    ev2 = [dict(e) for e in ev]
    ev2[i], ev2[i + 1] = ev2[i + 1], ev2[i]
    gen.fix_srcs(ev2)
    return ev, ev2


def score(ev, ctx, people):
    """返回 (分, 满分?, 明细)。"""
    chain, n = ctx["chain"], len(ctx["chain"])
    a, b = versions(ev)
    if legalize(b, people, ctx["z"], ctx["locs"]) is None or len(legalize(b, people, ctx["z"], ctx["locs"])) != len(b):
        return -1e9, False, "y illegal"
    La, Lb = gen.ledger(a, people, chain), gen.ledger(b, people, chain)
    s, ok, why = 0.0, True, []
    for L in (La, Lb):
        d = len(set(L["supports"][1:]))
        s += 3 * d
        if d < n:
            ok = False; why.append("eff")
    if La["golds"][n] != Lb["golds"][n]:
        s += 10
    else:
        ok = False; why.append("same")
    if La["golds"][:n] == Lb["golds"][:n]:
        s += 5
    else:
        ok = False; why.append("prefix")
    sts = [gen.render(ev_, ctx) for ev_ in (a, b)]
    gs = [La["golds"][n], Lb["golds"][n]]
    for name, f in rules.strict_rules(n).items():  # 成对口径：每条规则至少错一版（选项两种顺序 × 回退）
        ps = rules.pair_score(f, sts[0], sts[1], chain, gs[0], gs[1])
        s += 2 * (1 - ps)
        if ps > rules.STRICT_MAX:
            ok = False; why.append(name)
    for st, g in zip(sts, gs):
        if rules.robust_ok(st, chain, g):
            s += 2
        else:
            ok = False; why.append("robust")
    return s, ok, why


def random_event(rng, people, movers, z, locs):
    r = rng.random()
    if r < 0.35:
        return dict(kind="move", actor=z, dest=rng.choice(locs))
    if r < 0.40:
        return dict(kind="act", actor=z, tid=rng.choice(gen.NEUTRAL))
    return dict(kind="act", actor=rng.choice(movers), tid=rng.choice(["leave", "enter", "peek", "unpeek"]))


def mutate(rng, ev, people, movers, ctx):
    ev = [dict(e) for e in ev]
    op = rng.random()
    i = rng.randrange(1, len(ev) + 1)
    if op < 0.55:
        ev.insert(i, random_event(rng, people, movers, ctx["z"], ctx["locs"]))
    elif op < 0.75:
        j = rng.randrange(1, len(ev))
        if not ev[j].get("sw"):
            del ev[j]
    elif op < 0.9:
        j = rng.randrange(1, len(ev))
        if ev[j]["kind"] == "move":
            ev[j]["dest"] = rng.choice(ctx["locs"])
    else:  # 交换两个相邻非 sw 事件
        j = rng.randrange(1, len(ev) - 1)
        if not ev[j].get("sw") and not ev[j + 1].get("sw"):
            ev[j], ev[j + 1] = ev[j + 1], ev[j]
    return legalize(ev, people, ctx["z"], ctx["locs"])


def init(rng, n):
    scene, objs, pool = rng.choice(gen.SCENES)
    n_extra = rng.choice([0, 1])
    names = rng.sample(gen.NAMES, n + 1 + n_extra)
    z, chain, extras = names[0], names[1:n + 1], names[n + 1:]
    cast = names[:]
    rng.shuffle(cast)
    ctx = dict(scene=scene, obj=rng.choice(objs), locs=rng.sample(pool, 4), cast=cast, z=z, chain=chain, extras=extras)
    for _ in range(200):
        ev = gen.random_events(rng, n, z, chain, extras, ctx["locs"], rng.randint(3 * n + 4, 4 * n + 6))
        pts = gen.swap_points(ev)
        if pts:
            k = rng.choice(pts)
            ev[k]["sw"] = ev[k + 1]["sw"] = True
            ev = legalize(ev, names, z, ctx["locs"])
            if ev:
                return ev, ctx, names
    return None


CORE_VARIANT = "b"  # core3 变体：a = 12-01 第一版（pool/old_core3a），b = 段间挪动 0–5 且半数落金标（唯一一次补丁）


def init_core(rng, n):
    import core
    scene, objs, pool = rng.choice(gen.SCENES)
    names = rng.sample(gen.NAMES, n + 1)
    z, chain = names[0], names[1:]
    cast = names[:]; rng.shuffle(cast)
    locs = rng.sample(pool, 4)
    ctx = dict(scene=scene, obj=rng.choice(objs), locs=locs, cast=cast, z=z, chain=chain, extras=[])
    ev = legalize(core.core3(rng, n, rng.randint(1, n - 1), z, chain, locs, CORE_VARIANT), names, z, locs)
    return (ev, ctx, names) if ev else None


def search(n, seed, steps=4000, max_len=None, use_core=True):
    rng = random.Random(seed)
    got = init_core(rng, n) if use_core else init(rng, n)
    if not got:
        return None
    ev, ctx, people = got
    movers = ctx["chain"] + ctx["extras"]
    max_len = max_len or max(12 * n + 14, len(ev) + 10)
    import math
    best, ok, _ = score(ev, ctx, people)
    for step in range(steps):
        if ok:
            break
        cand = mutate(rng, ev, people, movers, ctx)
        if cand is None or len(cand) > max_len or len(cand) < 3 * n + 3:
            continue
        sc, ok2, _ = score(cand, ctx, people)
        temp = 2.0 * (1 - step / steps) + 0.05
        if sc >= best or rng.random() < math.exp((sc - best) / temp):
            ev, best, ok = cand, sc, ok2
    if not ok:
        return None
    a, b = versions(ev)
    flip = rng.random() < 0.5
    pair = {"x": a, "y": b} if not flip else {"x": b, "y": a}
    res = dict(n=n, seed=seed, ctx=ctx, people=people)
    for v, e in pair.items():
        for x in e:
            x.pop("sw", None)
        L = gen.ledger(e, people, ctx["chain"])
        res[v] = dict(events=e, story=gen.render(e, ctx), golds=L["golds"], supports=L["supports"],
                      question="以为".join(ctx["chain"]) + f"以为{ctx['obj']}现在在哪里？")
    return res


if __name__ == "__main__":
    import sys, time
    n, k = int(sys.argv[1]), int(sys.argv[2])
    t, got = time.time(), 0
    for s in range(k):
        r = search(n, 50_000_000 + 1000 * n + s)
        got += r is not None
    print(n, f"{got}/{k}", f"{time.time()-t:.0f}s")
