"""exp005 判分：读 items.jsonl + raw/{flash,opus}.jsonl（不含 *_smoke），出 judge.md。用法：uv run --no-project python _build/hard/judge.py
口径：成对准确率（x、y 两版都对）；首答口径=parsed_first，重试后口径=parsed；解析失败记错。Wilson 95%。
缺口格（预登记）：该格成对准确率（重试后口径）Wilson 上界 < .90，且该模型在该轴现实控制合并准确率 ≥ .95（否则「不可判」）；
捷径门（gate.md）超线的格不进判分。
"""
import json, math, sys
from collections import defaultdict
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "engine"))
from slab_engine import hard as H

def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)
def fmt(k, n):
    lo, hi = wilson(k, n); return f"{k}/{n}={k/n:.2f} [{lo:.2f},{hi:.2f}]" if n else "–"

items = {}
for l in open(HERE / "items.jsonl"):
    i = json.loads(l); items[i["key"]] = i
def load(cfg):
    r = {}
    for l in open(HERE / "raw" / f"{cfg}.jsonl"):
        d = json.loads(l)
        if d.get("status") == "ok": r[d["key"]] = d
    return r
raws = {c: load(c) for c in ("flash", "opus") if (HERE / "raw" / f"{c}.jsonl").exists()}
def correct(it, rec, mode):
    p = rec["parsed_first"] if mode == "first" else rec["parsed"]
    return p is not None and it["options"][p] == it["answer"]

cells = [f"{a}_L{lv}" for a, lv in H.CELLS]
axis_of = lambda t: t.split("_")[0]
out = ["# exp005 判分（自动生成，脚本 _build/hard/judge.py）\n"]
res = {}
for cfg, raw in raws.items():
    n_retry = sum(r["n_attempts"] > 1 for r in raw.values()); n_fail = sum(r["parsed"] is None for r in raw.values())
    out.append(f"\n## {cfg}\n\n完成 {len(raw)} 题；需重试 {n_retry}；重试后仍失败 {n_fail}；花费 list ${sum(r['cost_usd_list'] for r in raw.values()):.3f}（不含冒烟）\n")
    out.append("| 格 | 对数 | 首答 成对 | 重试后 成对 | x 单版 | y 单版 | 现实控制（重试后） |\n|---|---|---|---|---|---|---|")
    ctrl_axis = defaultdict(lambda: [0, 0]); cr = {}
    for t in cells:
        pairs = defaultdict(dict); ctl = [0, 0]
        for k, it in items.items():
            if it["type"] != t or k not in raw: continue
            if it["qkind"] == "belief": pairs[it["pair_id"]][it["version"]] = (it, raw[k])
            else: ctl[1] += 1; ctl[0] += correct(it, raw[k], "retry")
        ctrl_axis[axis_of(t)][0] += ctl[0]; ctrl_axis[axis_of(t)][1] += ctl[1]
        full = [p for p in pairs.values() if len(p) == 2]
        if not full and not ctl[1]: continue
        pf = sum(correct(*p["x"], "first") and correct(*p["y"], "first") for p in full)
        pr = sum(correct(*p["x"], "retry") and correct(*p["y"], "retry") for p in full)
        xs = sum(correct(*p["x"], "retry") for p in full); ys = sum(correct(*p["y"], "retry") for p in full)
        cr[t] = (pr, len(full))
        out.append(f"| {t} | {len(full)} | {fmt(pf, len(full))} | {fmt(pr, len(full))} | {fmt(xs, len(full))} | {fmt(ys, len(full))} | {fmt(*ctl)} |")
    out.append("\n**缺口判定**（Wilson 上界 < .90 且该轴控制 ≥ .95；控制不过 = 不可判）\n")
    for a in ("h1", "h2", "h3", "h4"):
        ck, cn = ctrl_axis[a]
        if not cn: continue
        ok = ck / cn >= .95; row = []
        for t in cells:
            if axis_of(t) != a or t not in cr: continue
            k, n = cr[t]; lo, hi = wilson(k, n)
            low = n > 0 and hi < .90
            row.append(f"{t}:{'缺口' if low and ok else ('低但控制不过' if low else '未掉')}")
            res[(cfg, t)] = (k, n, hi, low and ok)
        out.append(f"- {a} 控制 {fmt(ck, cn)} → {' · '.join(row)}")
(HERE / "judge.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
