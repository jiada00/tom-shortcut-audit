"""按预登记从 flash 结果选 opus 要跑的格，写出 keys 文件。用法：uv run --no-project python _build/hard/select_opus.py
规则：flash 成对（重试后）Wilson 上界 < .90 的格 + 每轴 1 个对照格（L1；h4 取 h4_L1）；opus 控制每格前 6 对。
若 flash 无一格掉分：opus 跑每轴 L3 各一格（h1_L3, h2_L3, h3_L3, h4_L3）。
上面同时过了捷径门（gate.md 无违规）。输出 _build/hard/opus_cells.txt（格）与 opus_keys.txt（题 key）。
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "engine")); sys.path.insert(0, str(HERE))
import importlib.util
from slab_engine import hard as H
items = [json.loads(l) for l in open(HERE / "items.jsonl")]
raw = {}
for l in open(HERE / "raw/flash.jsonl"):
    d = json.loads(l)
    if d.get("status") == "ok": raw[d["key"]] = d
import math
def hi(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return (c + h) / d
cells = [f"{a}_L{lv}" for a, lv in H.CELLS]; drop = []
for t in cells:
    pr = {}
    for it in items:
        if it["type"] == t and it["qkind"] == "belief" and it["key"] in raw:
            r = raw[it["key"]]; ok = r["parsed"] is not None and it["options"][r["parsed"]] == it["answer"]
            pr.setdefault(it["pair_id"], {})[it["version"]] = ok
    n = len(pr); k = sum(v.get("x") and v.get("y") for v in pr.values())
    if n and hi(k, n) < .90: drop.append((t, k, n))
chosen = [t for t, _, _ in drop]
if drop:
    for ax in ("h1", "h2", "h3", "h4"):
        if not any(t.startswith(ax) for t in chosen): chosen.append(f"{ax}_L1")
else:
    chosen = ["h1_L3", "h2_L3", "h3_L3", "h4_L3"]
(HERE / "opus_cells.txt").write_text("\n".join(chosen) + "\n")
keys = [i["key"] for i in items if i["type"] in chosen and i["run_opus"]]
(HERE / "opus_keys.txt").write_text("\n".join(keys) + "\n")
print("flash 缺口格:", drop or "无"); print("opus 格:", chosen, "题数", len(keys))
