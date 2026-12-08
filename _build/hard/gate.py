"""exp005 捷径门：每格 30 对上，每条字面规则的成对准确率（两版都对）。任一 > .50 的格 = 不进判分。
规则 = exp004 全部（shortcuts.RULES + ladder.LADDER_RULES）+ hard.HARD_RULES。输出 gate.md；有违规格退出码 1。
用法：uv run --no-project python _build/hard/gate.py [--seeds-offset N]
"""
import json, random, sys
from collections import defaultdict
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "engine"))
from slab_engine import hard as H, ladder as L, shortcuts as S

rules = {**S.RULES, **L.LADDER_RULES, **H.HARD_RULES}
items = [i for i in H.generate(30, 0) if i["qkind"] == "belief"]
types = [f"{a}_L{lv}" for a, lv in H.CELLS]
tot = {r: defaultdict(lambda: [0, 0]) for r in rules}
DRAWS = 100  # 带随机兜底的规则：对 100 个种子取期望（避免「一版必对、一版抛硬币」恰为 .50 时靠抽样噪声越线）
for name, fn in rules.items():
    acc = defaultdict(lambda: [0.0, 0])
    for sd in range(DRAWS):
        rng = random.Random(sd); ok = defaultdict(dict)
        for it in items:
            ok[(it["type"], it["pair_id"])][it["version"]] = fn(it, rng) == it["answer"]
        for (t, _), v in ok.items(): acc[t][0] += (v["x"] and v["y"]) / DRAWS; acc[t][1] += 1 if sd == 0 else 0
    for t, (k, n) in acc.items(): tot[name][t] = [k, n]
out = ["# exp005 捷径门（脚本 _build/hard/gate.py；每格 30 对，成对准确率（带随机兜底的规则取 100 个种子的期望，四舍五入到两位）；> .50 标 **粗体** = 该格不进判分）\n",
       "| 规则 | " + " | ".join(types) + " |\n|---|" + "---|" * len(types)]
bad = []
for name in rules:
    cells = []
    for t in types:
        k, n = tot[name][t]; v = round(k / n, 2)
        cells.append(f"**{v:.2f}**" if v > .5 else f"{v:.2f}")
        if v > .5: bad.append((name, t, round(v, 2)))
    out.append(f"| {name} | " + " | ".join(cells) + " |")
out.append("\n违规格：" + (", ".join(f"{n}@{t}={v}" for n, t, v in bad) or "无"))
(HERE / "gate.md").write_text("\n".join(out) + "\n")
print("\n".join(out)); sys.exit(1 if bad else 0)
