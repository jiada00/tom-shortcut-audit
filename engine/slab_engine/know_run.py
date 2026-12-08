"""exp023 开发集生成 + 门 + 规则组预跑。用法：python -m slab_engine.know_run <out_dir> [n_pairs] [seed]"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from .know_gates import run_gates, s16_pools
from .know_gen import cell_role, cells, generate_cell
from .know_rules import score_cell


def main(out, n=40, seed=1):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    allrows, report = [], {}
    for typ, tier in cells("dev"):  # v8：原 15 格顺序不变，二阶两格（AM1 / DM1）追加在后
        pairs, bs = generate_cell(typ, tier, n, seed)
        gates = run_gates(typ, pairs, bs)
        sc, b, br = score_cell(typ, pairs)
        report[f"{typ}{tier}"] = dict(role=cell_role(typ, tier), n_pairs=len(pairs), gates=gates, rules=sc, b=b, breaches=br)
        for pr in pairs:
            for it in pr:
                allrows.append({k: v for k, v in it.items() if k not in ("owner",)})
    report["S16"] = s16_pools()
    f = out / f"dev_seed{seed}.jsonl"
    with open(f, "w", encoding="utf-8") as fh:
        for r in allrows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    report["_file"] = dict(path=str(f), items=len(allrows), bytes=f.stat().st_size, sha256=sha)
    (out / f"report_seed{seed}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return report


if __name__ == "__main__":
    a = sys.argv
    r = main(a[1], int(a[2]) if len(a) > 2 else 40, int(a[3]) if len(a) > 3 else 1)
    for cell, v in r.items():
        if cell.startswith("_") or cell == "S16":
            continue
        bad = [g["name"] for g in v["gates"] if not g["ok"]]
        print(cell, v["role"], "b=%.3f" % v["b"], "击穿:", v["breaches"], "门未过:", bad)
    print(r["_file"])
