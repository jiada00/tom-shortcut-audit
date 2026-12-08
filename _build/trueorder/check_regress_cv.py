"""回归（coordinating agent 第 3 条）：跨阶先挑后验门在改动前的 core3a 小样本（pool/old_core3a/p3、p4）上必须复现锚点信号：
至少一个方向 T ≥ .30 且判 shortcut，否则说明门写错了。用法：python check_regress_cv.py"""
import json, build_set, anchor_cv
by = {}
for n in (3, 4):
    S = []
    for i, c in enumerate(map(json.loads, open(f"pool/old_core3a/p{n}.jsonl"))):
        p = build_set.make_pair(c, f"T{n}-{i:02d}", i % 2 == 0)
        if not p["bad"]: S.append(dict(pair_id=p["pair_id"], n=n, chain=p["chain"], x=p["x"], y=p["y"]))
    by[n] = S
R = anchor_cv.cross(by)
for r in R: print(r)
ok = any(r["T"] >= .30 and r["shortcut"] for r in R)
print("REGRESS OK" if ok else "REGRESS FAIL")
