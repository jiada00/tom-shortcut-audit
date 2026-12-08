"""exp030 Q2：训练涨分的留出机制（exp014 S5 的 val2 mislead 主卷 + 判别卷）上，涨的那部分「题组」能否被冻结捷径规则解释。
只读 exp014 S5 已有输出（$TOMAUDIT_CACHE/exp014/s5/<条件>/{val2,disc}_{o,s}.jsonl）与题集，不跑模型。
规则：引擎 engine/slab_engine/shortcuts.RULES 原样 9 条（msg_received_pa 评审时查出与 msg_received 在 val2/disc 全部题上逐题相同，删去）。
题组：val2 = (shell, pair_id) 的 x、y 两版（belief 主卷，main=True）；disc = pair_id 的 x、y、xp、yp 四版。组对 = 各版全对。
规则「解释」一个题组 = 该规则能让该组各版全对（含随机的规则取 200 个种子，概率 ≥ .5）；这只表示「该组不需要信念追踪就能答对」，不表示模型用了该规则。
主量（冻结）：(i) 未解释组上训练组正确率 − B0 正确率（family 整簇自助，下界 ≥.10 判「有涨分落在表内规则做不出的组」）；(ii) 富集度 = E_gain − 基线（基线 = B0 错的组里被规则解释的占比），上界 ≤.05 → 涨分不偏向规则组，下界 >.05 → 偏向规则组。disc 只报构造检查。
用法：uv run --no-project --with numpy python _build/exp030/q2_groups.py --res _build/exp030/res
"""
from __future__ import annotations

import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import argparse
import hashlib
import zlib
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
import slab_engine.shortcuts as S  # noqa: E402

PIN_SHORTCUTS = "48e18726484b82001e13d842ecdc72fed2ae922c24262eea88585acd26f5087a"
assert hashlib.sha256(open(S.__file__, "rb").read()).hexdigest() == PIN_SHORTCUTS, "shortcuts.py 与预登记钉住的 sha256 不符"

S5 = Path(_TA_CACHE) / "exp014/s5"
SEEDS = {"M": ["M_s11", "M_s12", "M_s13"], "C1": ["C1_s11", "C1_s12", "C1_s13"], "C0": ["C0_s11", "C0_s12"]}
BOOT = 2000


RULES = dict(S.RULES)


def groups(part):
    G = defaultdict(dict)
    for l in open(S5 / "items" / f"{part}.jsonl"):
        x = json.loads(l)
        if part == "val2" and not (x["qkind"] == "belief" and x.get("main")):
            continue
        G[(x["shell"], x["pair_id"])][x["version"]] = x
    return G


def explained(G):
    out = {}
    for g, vs in G.items():
        sc = [sum(all(fn(x, random.Random(s)) == x["answer"] for x in vs.values()) for s in range(200)) / 200 for fn in RULES.values()]
        out[g] = (max(sc) >= 0.5, {n: v for n, v in zip(RULES, sc)})
    return out


def correct(cond, part, order, G):
    """→ {组: 各版全对}（key 形如 shell|pair_id|version|qkind）。"""
    d = {}
    for l in open(S5 / cond / f"{part}_{order}.jsonl"):
        r = json.loads(l)
        d[r["key"]] = r["correct"]
    out = {}
    for (sh, pid), vs in G.items():
        out[(sh, pid)] = all(d[f"{sh}|{pid}|{v}|{x['qkind']}"] for v, x in vs.items())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--res", required=True)
    ap.add_argument("--conds", default="M,C1,C0", help="逗号分隔；冻结前测通路只许用 C0 / 不含 M")
    a = ap.parse_args()
    conds = a.conds.split(",")
    R = {}
    for part in ("val2", "disc"):
        G = groups(part)
        keys = sorted(G)
        EX = explained(G)
        ex = np.array([EX[k][0] for k in keys], float)
        fam = np.array([next(iter(G[k].values()))["family"] for k in keys])
        fu, fi = np.unique(fam, return_inverse=True)
        per_rule = {n: round(float(np.mean([EX[k][1][n] >= 0.5 for k in keys])), 3) for n in RULES}
        R[part] = dict(n_groups=len(keys), n_family=len(fu), rule_explains_share=round(float(ex.mean()), 3), per_rule_explains=per_rule, by_cond={})
        if part == "disc":
            R[part]["construct_check"] = f"{int(ex.sum())}/{len(keys)} 组被表内规则解释（构造检查，不进 Q2 判据）"
        for order in ("o", "s"):
            b0 = np.array([correct("B0_s0", part, order, G)[k] for k in keys], float)
            base_b0wrong = float(ex[b0 == 0].mean()) if (b0 == 0).any() else float("nan")
            for grp in conds:
                seeds = SEEDS[grp]
                cs = np.array([[correct(s, part, order, G)[k] for k in keys] for s in seeds], float)
                gain = (cs * (1 - b0)).mean(0)
                w0 = (1 - b0)
                def fam_sum(v):
                    return np.bincount(fi, weights=v, minlength=len(fu))
                FG, FGE, FW, FWE = fam_sum(gain), fam_sum(gain * ex), fam_sum(w0), fam_sum(w0 * ex)
                FU_t, FU_0, FNU = fam_sum(cs.mean(0) * (1 - ex)), fam_sum(b0 * (1 - ex)), fam_sum(1 - ex)
                def stats(ix):
                    g, ge, w, we = FG[ix].sum(), FGE[ix].sum(), FW[ix].sum(), FWE[ix].sum()
                    e_gain = ge / g if g > 0 else np.nan
                    base = we / w if w > 0 else np.nan
                    nu = FNU[ix].sum()
                    d_un = (FU_t[ix].sum() - FU_0[ix].sum()) / nu if nu > 0 else np.nan     # 未解释组上：训练正确率 − B0 正确率
                    return e_gain, base, e_gain - base, d_un, (g - ge) / g if g > 0 else np.nan
                all_ix = np.arange(len(fu))
                pt = stats(all_ix)
                rng = np.random.default_rng([20261210, zlib.crc32(f"{part}|{order}|{grp}".encode())])
                bs = np.array([stats(rng.integers(0, len(fu), len(fu))) for _ in range(BOOT)])
                ci = [[round(float(np.nanpercentile(bs[:, j], q)), 3) if np.isfinite(bs[:, j]).any() else None for q in (2.5, 97.5)] for j in range(5)]
                ngain = int(((cs * (1 - b0)).sum(0) > 0).sum())
                v_enrich = v_unex = "—"
                if part == "val2":
                    if ngain < 10:
                        v_enrich = v_unex = f"涨分组仅 {ngain} 个，不判"
                    else:
                        e = ci[2]
                        v_enrich = "涨分不偏向规则组" if e[1] is not None and e[1] <= 0.05 else ("涨分偏向规则组" if e[0] is not None and e[0] > 0.05 else "部分 / 判不了")
                        u = ci[3]
                        v_unex = "有涨分落在表内规则做不出的组（下界≥.10）" if u[0] is not None and u[0] >= 0.10 else "未见规则做不出的组上涨分（或看不清）"
                R[part]["by_cond"][f"{grp}|{order}"] = dict(
                    seeds=seeds, n_gain_groups=ngain, acc_b0=round(float(b0.mean()), 3), acc_train=round(float(cs.mean()), 3),
                    acc_train_on_explained=round(float(cs[:, ex == 1].mean()), 3) if ex.sum() else None,
                    acc_train_on_unexplained=round(float(cs[:, ex == 0].mean()), 3),
                    acc_b0_on_explained=round(float(b0[ex == 1].mean()), 3) if ex.sum() else None,
                    acc_b0_on_unexplained=round(float(b0[ex == 0].mean()), 3),
                    E_gain=round(float(pt[0]), 3) if pt[0] == pt[0] else None, base_B0wrong=round(float(pt[1]), 3),
                    enrichment=round(float(pt[2]), 3) if pt[2] == pt[2] else None, enrichment_ci=ci[2],
                    delta_unexplained=round(float(pt[3]), 3) if pt[3] == pt[3] else None, delta_unexplained_ci=ci[3],
                    gain_share_unexplained=round(float(pt[4]), 3) if pt[4] == pt[4] else None,
                    verdict_enrichment=v_enrich, verdict_unexplained=v_unex)
    for part in R:
        for grp in conds:
            vo, vs_ = R[part]["by_cond"][f"{grp}|o"], R[part]["by_cond"][f"{grp}|s"]
            vo["order_consistent"] = vs_["order_consistent"] = (vo["verdict_enrichment"] == vs_["verdict_enrichment"] and vo["verdict_unexplained"] == vs_["verdict_unexplained"])
    Path(a.res).mkdir(parents=True, exist_ok=True)
    json.dump(R, open(Path(a.res) / "q2.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(R, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
