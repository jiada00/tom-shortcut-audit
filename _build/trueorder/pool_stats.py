"""汇总 pool/p{n}.stats.jsonl：尝试数、成功数、init 失败、爬山失败及最常拒它的规则族前三（按族、按条）。
用法：python pool_stats.py n"""
import sys, json, collections
n = sys.argv[1]
R = [json.loads(l) for l in open(f"pool/p{n}.stats.jsonl")]
ok = sum(1 for r in R if r.get("ok")); init = sum(1 for r in R if r.get("fail") == "init")
cl = [r for r in R if r.get("fail") == "climb"]
fam, one = collections.Counter(), collections.Counter()
for r in cl:
    w = set(r["why"]); one.update(w)
    fam.update({x.split("_")[0] if "_" in x else x for x in w})
print(dict(n=n, tried=len(R), ok=ok, init_fail=init, climb_fail=len(cl), top_family=fam.most_common(3), top_rule=one.most_common(5)))
