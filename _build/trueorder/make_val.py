"""新验证集（coordinating agent）：读 pool/val_p{n}.jsonl → make_pair 合格的前 k 对 → val/samples.json（格式同 pkg3）。不进外审包、不进题池（种子记入 pool/held_review.json）。
用法：python make_val.py k"""
import sys, json, os
import build_set
k = int(sys.argv[1]); os.makedirs("val", exist_ok=True)
held = json.load(open("pool/held_review.json"))
pk = {(p["x"]["story"], p["y"]["story"]) for p in json.load(open("review/pkg3/samples.json"))}
S = []
for n in (3, 4):
    got = 0
    fs = [f for f in (f"pool/val_p{n}.jsonl", f"pool/val_p{n}b.jsonl") if os.path.exists(f)]
    for c in (json.loads(l) for f in fs for l in open(f)):
        if got >= k: break
        p = build_set.make_pair(c, f"V{n}-{got:02d}", got % 2 == 0)
        if p["bad"] or c["seed"] in held: print("skip", c["seed"], p["bad"]); continue
        assert (p["x"]["story"], p["y"]["story"]) not in pk
        S.append(dict(pair_id=p["pair_id"], n=n, chain=p["chain"], question=p["x"]["question"], seed=c["seed"],
                      x=dict(story=p["x"]["story"], gold=p["x"]["gold"], opts=p["x"]["opts"]), y=dict(story=p["y"]["story"], gold=p["y"]["gold"], opts=p["y"]["opts"])))
        held.append(c["seed"]); got += 1
json.dump(held, open("pool/held_review.json", "w"))
json.dump(S, open("val/samples.json", "w"), ensure_ascii=False, indent=1)
print({n: sum(s["n"] == n for s in S) for n in (3, 4)}, "held", len(held))
