"""exp023 验证集 / 封存集 / 控制题生成（含全部门与规则组）。

验证集（010 T11：每格 60 对，14 格）：
  cd engine && uv run python -m slab_engine.know_build --split val --per-cell 60 --start 14000000 \
      --ctl-n 8 --ctl-start 14500000 --out ../docs/experiments/exp023-who-knows-what/data/val
封存集（T12：每型 40 对，格内均分；种子段不公开，由维护者现场取、只在仓外保存其承诺哈希；输出放仓外）：
  cd engine && uv run python -m slab_engine.know_build --split sealed --per-type 40 --start <SEALED_SEED> \
      --ctl-n 8 --ctl-start <SEALED_CTL_SEED> --max-retries 8 --out $TOMAUDIT_CACHE/sealed/exp023
开发集控制题（冒烟用，不重生成主题目）：
  ... --split dev --no-main --ctl-n 8 --ctl-start 12900000 --out <dir>
每格种子 = start + ci·10000（ci = 该集 cells() 里的格序号），生成器内部再按 型+档 区分。
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from . import know_gen as G
from .know_ctrl import check_controls, generate_controls
from .know_gates import run_gates, s16_pools
from .know_rules import score_cell


def plan(split, per_cell=None, per_type=None):
    """[(型, 档, 对数)]。per_type：该型各格均分，余数给低档。"""
    cs = G.cells(split)
    out = []
    for t in list(G.TYPES) + list(G.SECOND):  # v8：二阶两格接在最后，原格 ci 不变
        ks = [k for (tt, k) in cs if tt == t]
        for i, k in enumerate(ks):
            if per_cell is not None:
                n = per_cell
            else:
                n = per_type // len(ks) + (1 if i < per_type % len(ks) else 0)
            out.append((t, k, n))
    return out


def _w(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return dict(path=str(path), items=len(rows), bytes=Path(path).stat().st_size,
                sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())


def build(split, out, start, per_cell=None, per_type=None, ctl_n=0, ctl_start=0, no_main=False, max_retries=0):
    out = Path(out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    report = {}
    if not no_main:
        rows = []
        for ci, (t, k, n) in enumerate(plan(split, per_cell, per_type)):
            tried = []
            for r in range(max_retries + 1):  # 门 / 击穿不过就把该格种子 +1 重出（只看结构门，不看任何模型数据）；每次尝试都记
                seed = start + ci * 10000 + r
                pairs, bs = G.generate_cell(t, k, n, seed, split)
                gates = run_gates(t, pairs, bs, split)
                sc, b, br = score_cell(t, pairs)
                bad = [g["name"] for g in gates if not g["ok"]]
                tried.append(dict(seed=seed, gates_failed=bad, breaches=br))
                if not bad and not br:
                    break
            report[f"{t}{k}"] = dict(role=G.cell_role(t, k), n_pairs=len(pairs), seed=seed, attempts=tried, gates=gates, rules=sc, b=b, breaches=br)
            for pr in pairs:
                for it in pr:
                    rows.append({kk: v for kk, v in it.items() if kk != "owner"})
        report["S16"] = s16_pools()
        report["_file"] = _w(out / f"{split}_seed{start}.jsonl", rows)
    if ctl_n:
        items = generate_controls(split, ctl_n, ctl_start)
        report["_controls"] = dict(checks=check_controls(items), file=_w(out / f"ctl_{split}_seed{ctl_start}.jsonl", items))
    tag = f"{split}_seed{start}" if not no_main else f"ctl_{split}_seed{ctl_start}"
    (out / f"report_{tag}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, choices=["dev", "val", "sealed"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--per-cell", type=int)
    ap.add_argument("--per-type", type=int)
    ap.add_argument("--ctl-n", type=int, default=0)
    ap.add_argument("--ctl-start", type=int, default=0)
    ap.add_argument("--no-main", action="store_true")
    ap.add_argument("--max-retries", type=int, default=0, help="某格门 / 击穿不过时种子 +1 重出，最多重试几次（封存集小样本建议 8）")
    a = ap.parse_args(argv)
    if not a.no_main and (a.per_cell is None) == (a.per_type is None):
        ap.error("主题目须且只须给 --per-cell 或 --per-type")
    r = build(a.split, a.out, a.start, a.per_cell, a.per_type, a.ctl_n, a.ctl_start, a.no_main, a.max_retries)
    for cell, v in r.items():
        if cell.startswith("_") or cell == "S16":
            continue
        bad = [g["name"] for g in v["gates"] if not g["ok"]]
        print(cell, f"n={v['n_pairs']} seed={v['seed']} 尝试{len(v['attempts'])}次", "b=%.3f" % v["b"], "击穿:", v["breaches"], "门未过:", bad)
    if "_file" in r:
        print(r["_file"])
    if "_controls" in r:
        print(r["_controls"])
    return r


if __name__ == "__main__":
    main()
