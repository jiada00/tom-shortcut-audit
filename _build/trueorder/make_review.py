"""评审 ① 第二轮（双谱系）材料：每阶从候选池尾部取 k 对（make_pair 合格的），写成评审样题；这些种子记入 pool/held_review.json，
build_set.assemble 与 make_blind 一律跳过，保证评审见过的题不进冻结题集。
用法：python make_review.py outdir k [阶列表如 345]"""
import sys, json, os, shutil
import build_set
outdir, k = sys.argv[1], int(sys.argv[2])
os.makedirs(outdir, exist_ok=True)
held_p = "pool/held_review.json"
held = json.load(open(held_p)) if os.path.exists(held_p) else []
S = []
for n in [int(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "3456")]:
    if not os.path.exists(f"pool/p{n}.jsonl"): continue
    cands = [json.loads(l) for l in open(f"pool/p{n}.jsonl")][::-1]
    got = 0
    for c in cands:
        if got >= k: break
        p = build_set.make_pair(c, f"R{n}-{got:02d}", got % 2 == 0)
        if p["bad"]: continue
        S.append(dict(pair_id=p["pair_id"], n=n, chain=p["chain"], question=p["x"]["question"],
                      x=dict(story=p["x"]["story"], gold=p["x"]["gold"], opts=p["x"]["opts"]), y=dict(story=p["y"]["story"], gold=p["y"]["gold"], opts=p["y"]["opts"])))
        if c["seed"] not in held: held.append(c["seed"])
        got += 1
json.dump(held, open(held_p, "w"))
json.dump(S, open(f"{outdir}/samples.json", "w"), ensure_ascii=False, indent=1)
print({n: sum(s["n"] == n for s in S) for n in (3, 4, 5, 6)}, "held", len(held))
