"""exp022 F11 冻结复验：在 exp017 生成器的全新种子段上，只跑冻结的 F11（R-a..R-g）+ F0 基线 + R-z 参照，只看一个 val 集。

预登记：docs/experiments/exp022-f11-frozen-replication/readme.md（判据冻结提交见该文件）。
生成器、认证、规则、计分全部 import exp017 的原代码（只读）：_build/interlock/{gen,run_all}.py、
[internal task record, unpublished]。本脚本只加：新种子段、M = 70、单集判定、结局。

用法：
  PYTHONHASHSEED=0 uv run --no-project --with scikit-learn python _build/gapa/exp022/run.py --fresh
  PYTHONHASHSEED=0 … run.py --check _build/interlock/out/val.jsonl   # 管线核对：在 exp017 已有 val 上复算 F11（不是本实验数据）
输出：_build/gapa/exp022/out/{fresh.jsonl, result_<tag>.json, result_<tag>.md}
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
from collections import Counter
from pathlib import Path

if os.environ.get("PYTHONHASHSEED") != "0":
    os.environ["PYTHONHASHSEED"] = "0"
    os.execv(sys.executable, [sys.executable] + sys.argv)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "out"
IL = ROOT / "_build" / "interlock"
sys.path.insert(0, str(IL))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


RA = _load("run_all_ro", IL / "run_all.py")   # 带入 ILGEN、R2（r2_rules）、certify、f0、f11、evaluate、binom_sf
ILGEN, R2 = RA.ILGEN, RA.R2

# ── 冻结常量（readme §三）──
SEED_BASE = 15_000_000          # 全新种子段：15,000,000 + ci·10,000 + i，i < PER
PER = 40
SPLIT = "frz"
F11_MEMBERS = sorted(k for k in R2.RULES if k not in R2.REPLAY)   # R-a..R-g，7 条，不增删
M = 70                          # 7 规则 × 10 格 × 1 集
ALPHA = .05 / M
MARGIN = .20
OUTCOME_CELLS = 5               # 判据一：F11 族在 ≥ 5 格击穿
TOL = .08                       # 判据二：逐规则合并 acc 与 exp017 val 合并 acc 之差的容差
RULES_WITHIN = 6                # 判据二：7 条里 ≥ 6 条落在容差内
REF_MIN = .95                   # R-z 合并 acc 低于此值 → 生成器/认证异常，结局作废待查
SMALL_CELL = 30                 # 保留对数 < 30 的格标「样本不足」
# exp017 val 逐规则合并 acc（k/N，见 runs.md 第 1 行 result_check_val.json，与 exp017 tables.json val 一致）
EXP017_VAL = {"R-a": (145, 399), "R-b": (160, 399), "R-c": (301, 399), "R-d": (267, 399),
              "R-e": (128, 399), "R-f": (34, 399), "R-g": (385, 399)}
# 冻结件哈希（readme §二），--fresh 时逐个断言
FROZEN = {"_build/interlock/gen.py": "69945f82", "_build/interlock/run_all.py": "a1c1804f",
          "_build/interlock/textcheck.py": "3d32bd58", "[internal task record, unpublished]": "83063041"}
README = "docs/experiments/exp022-f11-frozen-replication/readme.md"


def sha8(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:8]


def git(*a):
    import subprocess
    return subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True).stdout.strip()


def provenance(fresh):
    """冻结先于数据的机器可查证据：HEAD、冻结件与本脚本哈希、readme/run.py 是否已入库且未改动。"""
    me = str(Path(__file__).resolve().relative_to(ROOT))
    pv = dict(head=git("rev-parse", "HEAD"), run_py_sha8=sha8(__file__),
              frozen={f: sha8(ROOT / f) for f in FROZEN},
              readme_first_commit=git("log", "--diff-filter=A", "--format=%H %cI", "--", README).split("\n")[-1],
              dirty=git("status", "--porcelain", "--", README, me) or "")
    if fresh:
        bad = {f: h for f, h in pv["frozen"].items() if h != FROZEN[f]}
        assert not bad, f"冻结件哈希与 readme §二 不符：{bad}"
        assert pv["readme_first_commit"], "readme 尚未入库：先提交冻结，再跑 --fresh"
        assert not pv["dirty"], f"readme 或 run.py 有未提交改动：{pv['dirty']}"
    return pv


def generate(path):
    with open(path, "w") as f:
        for ci, (skel, n) in enumerate(ILGEN.CELLS):
            for i in range(PER):
                sd = SEED_BASE + ci * 10_000 + i
                f.write(json.dumps(ILGEN.gen_one(sd, skel, n, SPLIT), ensure_ascii=False) + "\n")
            print(f"{skel} n={n}: done", flush=True)


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--fresh", action="store_true")
    g.add_argument("--check", help="管线核对用的已有题集（不是本实验数据）")
    a = ap.parse_args()
    assert len(F11_MEMBERS) == 7, F11_MEMBERS
    OUT.mkdir(parents=True, exist_ok=True)
    prov = provenance(a.fresh)
    if a.fresh:
        p, tag = OUT / "fresh.jsonl", "fresh"
        if not p.exists():
            import datetime
            prov["generated_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
            generate(p)
        else:
            prov["generated_at"] = "复用已有 fresh.jsonl（首次生成时间见 runs.md 与 result_fresh.json 首版）"
    else:
        p, tag = Path(a.check), "check_" + Path(a.check).stem
    items = [json.loads(l) for l in open(p)]
    keep, void, gfail = RA.certify(items)
    print(f"[{tag}] {len(items)} 对，生成失败 {len(gfail)}，认证作废 {len(void)}，保留 {len(keep)}", flush=True)
    ans = {}
    for it in keep:
        for v in "AB":
            X = it[v]
            for k, x in {**RA.f0(it, X), **RA.f11(X)}.items():
                ans.setdefault(k, {})[(it["pair_id"], v)] = x
    tab, base = RA.evaluate({"val": keep}, {"val": ans})
    judged = [r for r in tab if r.startswith("F11·")]
    assert sorted(r.split("·", 1)[1] for r in judged) == F11_MEMBERS
    tests = [(r, c) for r in judged for c in tab[r]["val"]]
    assert len(tests) <= M, len(tests)
    rows, broken = [], []
    for r, c in sorted(tests):
        k, N, acc = tab[r]["val"][c][:3]
        b = base["val"][c]["b"]
        p0 = max(b, base["val"][c]["rnd"])
        pv = RA.binom_sf(k, N, p0)
        hit = acc - b >= MARGIN and pv < ALPHA
        rows.append(dict(rule=r, cell=c, k=k, N=N, acc=round(acc, 3), b=round(b, 4), p=pv,
                         wilson=RA.wilson(k, N), broken=hit))
        if hit:
            broken.append((r, c))
    cells_hit = sorted({c for _, c in broken})
    per_rule = Counter(r for r, _ in broken)
    ref = {c: tab[r]["val"][c][:3] for r in tab if r.startswith("REF·") for c in tab[r]["val"]}
    pooled = {r: round(sum(tab[r]["val"][c][0] for c in tab[r]["val"]) / sum(tab[r]["val"][c][1] for c in tab[r]["val"]), 3)
              for r in tab if not r.startswith("F0·")}
    # 判据二：逐规则合并 acc 与 exp017 val 之差
    diff = {}
    for r in judged:
        rid = r.split("·", 1)[1].split()[0]
        kk = sum(tab[r]["val"][c][0] for c in tab[r]["val"]); nn = sum(tab[r]["val"][c][1] for c in tab[r]["val"])
        k0, n0 = EXP017_VAL[rid]
        diff[rid] = dict(new=round(kk / nn, 4), exp017=round(k0 / n0, 4), d=round(kk / nn - k0 / n0, 4),
                         within=abs(kk / nn - k0 / n0) <= TOL)
    n_within = sum(v["within"] for v in diff.values())
    ref_pooled = sum(v[0] for v in ref.values()) / sum(v[1] for v in ref.values())
    c1, c2 = len(cells_hit) >= OUTCOME_CELLS, n_within >= RULES_WITHIN
    if ref_pooled < REF_MIN:
        outcome = "作废待查（R-z < .95）"
    elif c1 and c2:
        outcome = "复现"
    elif c1 or cells_hit:
        outcome = "部分复现"
    else:
        outcome = "未复现"
    if a.check:
        outcome = f"（核对模式，不是结局；按判据会得：{outcome}）"
    broken6000 = [x for x in rows if x["acc"] - x["b"] >= MARGIN and x["p"] < .05 / 6000]
    small = [c for c, n in Counter(RA.cell(it) for it in keep).items() if n < SMALL_CELL]
    res = dict(input=str(p), sha8=sha8(p), n_items=len(items), gen_fail=gfail, void=[v["pair_id"] for v in void],
               kept=len(keep), per_cell=dict(Counter(RA.cell(it) for it in keep)), M=M, alpha=ALPHA,
               members=F11_MEMBERS, rows=rows, cells_broken=cells_hit, per_rule=dict(per_rule),
               outcome=outcome, crit1_cells=len(cells_hit), crit2_rules_within=n_within, rule_diff=diff,
               ref_pooled=ref_pooled, cells_broken_M6000=len({x["cell"] for x in broken6000}),
               small_cells=small, pooled=pooled, ref=ref, base=base["val"], provenance=prov)
    (OUT / f"result_{tag}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=list))
    L = [f"# exp022 结果（{tag}，run.py 自动生成）", "",
         f"输入 `{p}` sha256 {res['sha8']}；保留 {len(keep)} 对（生成失败 {len(gfail)}，认证作废 {len(void)}）。"
         f"M = {M}，α = {ALPHA:.2e}，击穿 = acc − b ≥ .20 且 p < α。", "",
         f"**结局：{outcome}**（判据一 F11 击穿格 {len(cells_hit)}/10：{', '.join(cells_hit) or '无'}；"
         f"判据二 规则合并 acc 落在 exp017 val ±{TOL} 内 {n_within}/7；R-z 合并 {ref_pooled:.3f}）", "",
         f"附：M = 6000 口径击穿格 {res['cells_broken_M6000']}/10；样本不足格 {small or '无'}；"
         f"HEAD {prov["head"][:7]}，run.py {prov["run_py_sha8"]}", "",
         "| 规则 | 本次合并 | exp017 val | 差 | 容差内 |", "|---|---|---|---|---|",
         *[f"| {k} | {v['new']:.3f} | {v['exp017']:.3f} | {v['d']:+.3f} | {'是' if v['within'] else '否'} |" for k, v in sorted(diff.items())],
         "",
         "| 规则 | " + " | ".join(RA.CELLS) + " | 合并 | 击穿格 |", "|---|" + "---|" * (len(RA.CELLS) + 2)]
    for r in sorted(tab):
        if r.startswith("F0·"):
            continue
        cells = [f"{tab[r]['val'][c][2]:.2f}{'*' if (r, c) in broken else ''}" if c in tab[r]["val"] else "—" for c in RA.CELLS]
        L.append(f"| {r} | " + " | ".join(cells) + f" | {pooled[r]:.3f} | {per_rule.get(r, '')} |")
    L += ["", "`*` = 击穿；REF = 求解参照（全局重放），不判。"]
    (OUT / f"result_{tag}.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:16]))


if __name__ == "__main__":
    main()
