"""冻结题集：3–10 阶各 24 对（前 12 = 主池 main，后 12 = 备用池 spare，仅供加密），含全部问型。用法：python build_set.py items.jsonl"""
import json, random, sys, hashlib
import gen, gates, scan, replay, check_replay

def pair_items(p, pi, n, blk):
    items = []
    rng = random.Random(p["seed"])
    for ver in "xy":
        d = p[ver]
        def add(qk, q, opts, gold_loc, pool):
            items.append(dict(key=f"{p['pair_id']}|{ver}|{qk}", task="order", cond="implicit", level=n, pool=pool, pair_id=p["pair_id"], version=ver,
                      qkind=qk, block=blk, story=d["story"], question=q, options=opts, gold_idx=opts.index(gold_loc), story_chars=len(d["story"])))
        add("main", d["question"], p["opts"], d["gold"], "main")
        for pi2, pc in enumerate(d["pcs"], 1):
            o = ["看见了", "没看见"] if (pi + pi2) % 2 == 0 else ["没看见", "看见了"]
            add(f"pc{pi2}", pc["q"], o, "看见了" if pc["gold_yes"] else "没看见", "ctrl")
        oth = rng.choice([l for l in p["ctx"]["locs"] if l != d["reality"]])
        o = [d["reality"], oth] if pi % 2 == 0 else [oth, d["reality"]]
        add("rc", f"现在{p['ctx']['obj']}实际在哪里？", o, d["reality"], "ctrl")
        for l in d["ladder"]:
            oth = rng.choice([x for x in p["ctx"]["locs"] if x != l["gold"]])
            o = [l["gold"], oth] if (pi + l["k"]) % 2 == 0 else [oth, l["gold"]]
            add(f"lad{l['k']}", l["q"], o, l["gold"], "ladder")
    return items

def assemble():
    items, info = [], {}
    for n in range(3, 11):
        seed0 = 100000 * n
        for attempt in range(200):
            ps, tries = gen.gen_set(n, 24, seed0 + attempt * 5000)
            ok = all(gates.worst(b)[0] <= 0.40 for b in (ps[:12], ps[12:], ps))
            if ok and not any(check_replay.check_pair(p) for p in ps) and not any(scan.scan(p[v]["story"]) for p in ps for v in "xy"):
                break
        else:
            raise SystemExit(f"n={n} 门过不去")
        info[n] = dict(seed0=seed0 + attempt * 5000, attempt=attempt, worst_main=gates.worst(ps[:12])[0], worst_spare=gates.worst(ps[12:])[0], worst_all=gates.worst(ps)[0])
        for pi, p in enumerate(ps):
            items += pair_items(p, pi, n, "main" if pi < 12 else "spare")
    return items, info

if __name__ == "__main__":
    items, info = assemble()
    with open(sys.argv[1], "w") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    sc = {str(n): {b: gates.baselines(gen.gen_set(n, 24, info[n]["seed0"])[0][sl]) for b, sl in (("main", slice(0, 12)), ("spare", slice(12, 24)), ("all", slice(0, 24)))} for n in range(3, 11)}
    json.dump(sc, open(sys.argv[1].replace(".jsonl", "_shortcuts.json"), "w"), ensure_ascii=False, indent=1)
    print(len(items), "items; sha256", hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest()[:16])
    print(json.dumps(info, ensure_ascii=False))
