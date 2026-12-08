"""生成 exp005 题集：_build/hard/items.jsonl（12 格 × 30 对 belief + 每格 12 对现实控制 = 864 题）。确定性：同引擎同输出。
opus 现实控制只跑每格前 6 对（run_opus=True，控制 ≥5 对/格）；belief 题全部 run_opus=True，具体跑哪些格由 --only 文件决定。
用法：uv run --no-project python _build/hard/make_items.py
"""
import hashlib, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
from slab_engine import hard as H
items = H.generate(30, 12)
for it in items:
    it["run_opus"] = it["qkind"] == "belief" or it["pair_idx"] < 6
out = Path(__file__).parent / "items.jsonl"
out.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items))
print(len(items), sum(i["run_opus"] for i in items), hashlib.sha256(out.read_bytes()).hexdigest()[:8])
