"""exp015 v2 · 核 v2 与 v1 的家族 / 种子 / 题面不重叠，及外审包不含 v2 验证集 pair_id。
用法：uv run python check_overlap_v2.py [外审包目录]"""
import json, sys
from pathlib import Path
H = Path(__file__).resolve().parent
V1 = H.parent / "narrgen" / "v1"
load = lambda p: [json.loads(l) for l in open(p)]  # noqa: E731
v1 = load(V1 / "dev.jsonl") + load(V1 / "val.jsonl")
v2d, v2v = load(H / "v2" / "dev.jsonl"), load(H / "v2" / "val.jsonl")
v2 = v2d + v2v
ok = True
f1, f2 = {it["family"] for it in v1}, {it["family"] for it in v2}
r1, r2 = (min(f1), max(f1)), (min(f2), max(f2))
inter = f1 & f2
print(f"家族：v1 {len(f1)} 个 {r1}；v2 {len(f2)} 个 {r2}；交集 {len(inter)}")
ok &= not inter and (r1[1] < r2[0] or r2[1] < r1[0])
fd, fv = {it["family"] for it in v2d}, {it["family"] for it in v2v}
print(f"v2 开发 / 验证家族交集 {len(fd & fv)}")
ok &= not (fd & fv)
s1 = {it[v]["story"] for it in v1 for v in "AB"}
s2 = {it[v]["story"] for it in v2 for v in "AB"}
print(f"题面全文交集 {len(s1 & s2)}")
ok &= not (s1 & s2)
p1, p2 = {it["pair_id"] for it in v1}, {it["pair_id"] for it in v2}
print(f"pair_id 交集 {len(p1 & p2)}")
ok &= not (p1 & p2)
if len(sys.argv) > 1:
    vids = {it["pair_id"] for it in v2v}
    blob = "".join(p.read_text(errors="ignore") for p in Path(sys.argv[1]).rglob("*") if p.is_file())
    hit = [p for p in vids if p in blob]
    vst = {it[v]["story"] for it in v2v for v in "AB"}
    hit_s = [1 for s in vst if s in blob]
    print(f"外审包含 v2 验证集 pair_id {len(hit)} 个、验证集题面 {len(hit_s)} 篇；含字样 'gold' {blob.count('gold')}、'specs' {blob.count('specs')}")
    ok &= not hit and not hit_s and "gold" not in blob and "specs" not in blob
print("OVERLAP OK" if ok else "OVERLAP FAIL")
