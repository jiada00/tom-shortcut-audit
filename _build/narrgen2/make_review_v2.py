"""exp015 v2 · G-d 外审包：只放开发集题（每格 K 对，只含故事 / 问句 / 选项，不含金标、事件规格、认证字段）+ 生成说明。
用法：python make_review.py <版本> <K> <包目录>；生成说明 review/gen_notes_v2.md 由人写，本脚本照抄进包。"""
import json, random, sys, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ver, K, out = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
dev = [json.loads(l) for l in (HERE / ver / "dev.jsonl").open()]
rng = random.Random(f"review|{ver}|v2")
by = {}
for it in dev:
    by.setdefault(f"{it['skel']}-{it['n']}", []).append(it)
rows = []
for cell, its in by.items():
    for it in rng.sample(its, K):
        rows.append(dict(pair_id=it["pair_id"], cell=cell, question=it["A"]["question"], options=it["A"]["options"],
                         A=it["A"]["story"], B=it["B"]["story"]))
with (out / "dev_items.jsonl").open("w") as fh:
    for r in rows:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
shutil.copy(HERE / "review" / "gen_notes_v2.md", out / "gen_notes.md")
print(len(rows), "pairs ->", out)
