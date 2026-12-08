"""由冻结题集生成运行计划（整对一组，对内按 key 序）。用法：
python make_plan.py --items items.jsonl --levels 3 4 5 6 7 --block main --kinds all|opus --out plan.json
kinds=all：全部问型（flash 含降阶梯）；opus：main+pc1+rc（不含 pc2、降阶梯）；ladn1：main+pc1+pc2+rc+只问 n-1 阶前缀。
"""
import argparse, json, collections
ap = argparse.ArgumentParser()
ap.add_argument("--items", required=True); ap.add_argument("--levels", type=int, nargs="+", required=True)
ap.add_argument("--block", required=True, choices=["main", "spare"]); ap.add_argument("--kinds", default="all", choices=["all", "opus", "ladn1"])
ap.add_argument("--pairs", type=int, default=12); ap.add_argument("--out", required=True)
a = ap.parse_args()
items = [json.loads(l) for l in open(a.items)]
def keep(it):
    q = it["qkind"]
    if a.kinds == "all": return True
    if a.kinds == "opus": return q in ("main", "pc1", "rc")
    return not q.startswith("lad") or q == f"lad{it['level'] - 1}"
by = collections.defaultdict(list)
for it in items:
    if it["level"] in a.levels and it["block"] == a.block and keep(it): by[it["pair_id"]].append(it["key"])
groups = [{"gid": pid, "keys": ks, "need_after": 0.0} for pid, ks in by.items()]
# 阶升序、同阶按 pair_id 序
groups.sort(key=lambda g: (int(g["gid"].split("-")[0][1:]), g["gid"]))
json.dump({"groups": groups}, open(a.out, "w"), ensure_ascii=False, indent=0)
print(a.out, len(groups), "组", sum(len(g["keys"]) for g in groups), "调用")
