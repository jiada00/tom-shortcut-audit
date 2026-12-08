"""exp021 冒烟（readme §六，评审① P1-5.3）：Base 模型对前 3 道题（第 0 呈现）贪心续写 24 token，人工看是否在给字母。
用法：uv run --no-project --with mlx-lm python _build/fprint/smoke_base.py --model <Base 路径>
输出 out/smoke_base_<模型名>.txt（不入库）。"""
import argparse
import json
from pathlib import Path

import run_model as RM

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True)
ap.add_argument("--n", type=int, default=3)
a = ap.parse_args()
from mlx_lm import generate, load
model, tok = load(str(Path(a.model).expanduser()))
items = RM.ordered([json.loads(l) for l in open(HERE / "set" / "diag.jsonl")])
items = [x for x in items if x["uid"].endswith("#s0")][: a.n]
out = HERE / "out" / f"smoke_base_{Path(a.model).name}.txt"
out.parent.mkdir(exist_ok=True)
with open(out, "w") as f:
    for it in items:
        p = RM.render(tok, True, it, False)
        g = generate(model, tok, prompt=p, max_tokens=24)
        f.write(f"=== {it['uid']} gold={it['options'].index(it['gold'])} K={len(it['options'])}\n…{p[-120:]}\n>>>{g!r}\n\n")
print(out.read_text())
