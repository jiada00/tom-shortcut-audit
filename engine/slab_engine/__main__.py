"""用法：
  uv run python -m slab_engine gen  --n 100 --out <目录>   出开发+验收集（不出封存家族）
  uv run python -m slab_engine gen  --n 100 --shells chat,log,table --out <目录>   另出外壳版
  uv run python -m slab_engine gmat --n 200 --out <目录>   G 组材料（训练池，只取开发家族）
  uv run python -m slab_engine shortcuts --inp <题集.jsonl>  跑捷径规则表（按外壳分表）
  uv run python -m slab_engine release --out ../_build/0a-v2   出 开发/验收集 + G 组 + 人审单，机器验收
  uv run python -m slab_engine seal --build ../_build/0a-v2 --cache $TOMAUDIT_CACHE/sealed/0a-v2  出封存集到仓外（只一次，只打印哈希）
"""
from __future__ import annotations

import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import argparse
import json
from pathlib import Path

from .gen import generate
from .gmat import generate_g
from .score import oracle, pair_scores
from .shortcuts import RULES


def main():
    ap = argparse.ArgumentParser(prog="slab_engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen")
    g.add_argument("--n", type=int, default=100, help="每型对数")
    g.add_argument("--seed", type=int, default=0)
    g.add_argument("--shells", default="", help="逗号分隔：chat,log,table")
    g.add_argument("--out", required=True)
    m = sub.add_parser("gmat")
    m.add_argument("--n", type=int, default=200, help="每型组数")
    m.add_argument("--seed", type=int, default=0)
    m.add_argument("--out", required=True)
    PRE = "../docs/experiments/exp001-0a-question-set"
    r = sub.add_parser("release")
    r.add_argument("--out", required=True)
    r.add_argument("--n-dev", type=int, default=100)
    r.add_argument("--n-val", type=int, default=50)
    r.add_argument("--n-g", type=int, default=200)
    r.add_argument("--prereg", default=f"{PRE}/readme.md")
    z = sub.add_parser("seal")
    z.add_argument("--build", required=True, help="release 的输出目录（查跨份重复与家族）")
    z.add_argument("--n", type=int, default=50)
    z.add_argument("--cache", required=True, help=_os.path.join(_TA_CACHE, "sealed/<版本>"))
    z.add_argument("--prereg", default=f"{PRE}/readme.md")
    z.add_argument("--manifest", default=f"{PRE}/sealed-manifest.json")
    s = sub.add_parser("shortcuts")
    s.add_argument("--inp", required=True)
    a = ap.parse_args()

    if a.cmd == "gen":
        items = generate(a.n, a.seed, shells=tuple(x for x in a.shells.split(",") if x))
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        for sp in ("dev", "val"):
            with open(out / f"{sp}.jsonl", "w") as f:
                for it in items:
                    if it["split"] == sp:
                        f.write(json.dumps(it, ensure_ascii=False) + "\n")
        print(f"{len(items)} items -> {out}")
    elif a.cmd == "release":
        from .release import build
        rep = build(Path(a.out), a.n_dev, a.n_val, a.n_g, Path(a.prereg))
        print(json.dumps({k: rep[k] for k in ("checks", "a4_failures", "families", "gmat_sets")}, ensure_ascii=False))
        print({sp: {k: v for k, v in rep["integrity"][sp].items() if k != "pairs_by_group"} for sp in ("dev", "val")})
    elif a.cmd == "seal":
        from .release import seal
        man = seal(Path(a.cache).expanduser(), a.n, Path(a.prereg), Path(a.build), Path(a.manifest))
        print(json.dumps(man, ensure_ascii=False, indent=1))
    elif a.cmd == "gmat":
        gs = generate_g(a.n, a.seed)
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        with open(out / "gmat_train.jsonl", "w") as f:
            for g in gs:
                f.write(json.dumps(g, ensure_ascii=False) + "\n")
        print(f"{len(gs)} sets -> {out / 'gmat_train.jsonl'}")
    else:
        all_items = [json.loads(l) for l in open(a.inp)]
        for sh in sorted({it.get("shell", "story") for it in all_items}):
            items = [it for it in all_items if it.get("shell", "story") == sh]
            print(f"== {sh}")
            rows = {"oracle": pair_scores(items, oracle)}
            for name, fn in RULES.items():
                rows[name] = pair_scores(items, fn)
            cols = list(rows["oracle"].keys())
            print("rule".ljust(16) + "".join(c[:12].rjust(13) for c in cols))
            for name, r in rows.items():
                print(name.ljust(16) + "".join(str(r.get(c, "")).rjust(13) for c in cols))


if __name__ == "__main__":
    main()
