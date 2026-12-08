"""盲答评审材料：每阶取 k 对开发对（不在冻结题集里的候选），x 版给评审甲、y 版给评审乙；只给故事、问题与选项，不给金标。
用法：python make_blind.py outdir k items_pairs.json"""
import sys, json, os
import build_set
outdir, k, used = sys.argv[1], int(sys.argv[2]), json.load(open(sys.argv[3]))
used_seeds = {p["seed"] for ps in used.values() for p in ps}
if os.path.exists("pool/held_review.json"): used_seeds |= set(json.load(open("pool/held_review.json")))  # 评审见过的不进盲答
os.makedirs(outdir, exist_ok=True)
keys = {"x": [], "y": []}; ans = []
for n in (3, 4, 5, 6):
    got = 0
    for l in open(f"pool/p{n}.jsonl"):
        c = json.loads(l)
        if c["seed"] in used_seeds: continue
        p = build_set.make_pair(c, f"B{n}-{got}", got % 2 == 0)
        if p["bad"]: continue
        for v in "xy":
            d = p[v]
            qs = [dict(qid="main", q=d["question"], options=d["opts"])] + \
                 [dict(qid=f"pc{j}", q=pc["q"], options=["看见了", "没看见"]) for j, pc in enumerate(d["pcs"], 1)] + \
                 [dict(qid="rc", q=f"现在{p['ctx']['obj']}实际在哪里？", options=d["opts"])]
            keys[v].append(dict(id=f"{p['pair_id']}", n=n, story=d["story"], questions=qs))
            ans.append(dict(id=p["pair_id"], ver=v, main=d["gold"], pc=[pc["gold_yes"] for pc in d["pcs"]], rc=d["reality"]))
        got += 1
        if got >= k: break
for v in "xy":
    json.dump(keys[v], open(f"{outdir}/blind_{v}.json", "w"), ensure_ascii=False, indent=1)
json.dump(ans, open(f"{outdir}/answers_PRIVATE.json", "w"), ensure_ascii=False, indent=1)
print({v: len(keys[v]) for v in "xy"})
