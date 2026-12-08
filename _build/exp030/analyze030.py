"""exp030 分析：训练后（M/C1/C0）对不训（B0）的捷径指纹变化。判据见 docs/experiments/exp030-posttrain-fingerprint/readme.md（冻结后不改）。
复用 exp021 的 classify.Cell / classify.classify / analyze.fill（只读 import，不改）。
用法：uv run --no-project --with numpy python _build/exp030/analyze030.py --out $TOMAUDIT_CACHE/exp030/out --res _build/exp030/res
输出：res/primary.json（每格 Δ、CI、判）、res/floor.json（模拟功效）、res/primary.md。
"""
from __future__ import annotations

import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import argparse
import hashlib
import json
import sys
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np

MAIN = Path(_os.path.join(_TA_ROOT, "_build/fprint"))
sys.path.insert(0, str(MAIN))
import analyze as A  # noqa: E402
import classify as C  # noqa: E402

CELLS = ["il:n3", "il:n4", "lb:next2", "lb:next3", "lb:next4", "lk:k1", "lk:k2", "lk:k3", "lk:k4"]  # lb:why2-4 判「诊断不了」，不进
SEEDS = {"M": ["M_s11", "M_s12", "M_s13"], "C1": ["C1_s11", "C1_s12", "C1_s13"], "C0": ["C0_s11", "C0_s12"]}
MIN_EFF = 0.10       # 判方向要求的最小效应（点估计）
EQ_BAND = 0.20       # 「未见变化」要求三个分量的 95% 区间都在 ±EQ_BAND 内
SEED_MIN = 0.05      # 种子门：单种子同号且 |Δ|≥此值
FMT_GATE = 0.20      # 任一条件在该格的格式错误率超过它 → 该格不进任何方向
BOOT = 2000
SEED_BOOT = 20261208
FLOOR_GRID = [0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0]
POWER = 0.8
FA_MAX = 0.05        # f=0 时某方向误报率超过它 → 该格该方向作废
FLOOR_MAX = 0.5      # f* 大于它 → 该格该方向「看不清」
PIN = {"classify.py": "c06f808aba09c9f64ab612bcd679868c1b5f579698b43ba8de6129be8fed1eb3",
       "analyze.py": "91d996d7a65763e81882d15e267bf60e3cd393e4bf6f14ce8b034dd0b5c70f33",
       "set/strategies.json": "f6a674f876e65eb5c963d053121421a1637da60587af90574aef965e863a43db",
       "set/diag.jsonl": "d60127546e901f9e03b70ffbaa146d725d454cf2687e687c3aa6b36198bad1a7"}
N_MIN = 24           # 配对有效题（complete-case 后）下限，不足 → 判不了·有效题不足
EXPECT = ["B0", "M_s11", "M_s12", "M_s13", "C1_s11", "C1_s12", "C1_s13", "C0_s11", "C0_s12"]


def check_pins():
    for f, h in PIN.items():
        assert hashlib.sha256(open(MAIN / f, "rb").read()).hexdigest() == h, f"依赖 {f} 的 sha256 与预登记不符"


check_pins()


def load(out, names):
    items = {}
    for l in open(MAIN / "set" / "diag.jsonl"):
        it = json.loads(l)
        items[it["uid"]] = it
    meta = json.load(open(MAIN / "set" / "strategies.json"))
    D = {}
    for n in names:
        by = defaultdict(lambda: defaultdict(dict))
        for l in open(Path(out) / f"{n}_logit.jsonl"):
            r = json.loads(l)
            by[r["key"]][r["base"]][r["pres"]] = r
        D[n] = by
    return items, meta, D


def rows(items, meta, by, key, uids):
    """→ ans[i][p]（字母质量 < MASS_MIN 记 None，同 exp021 analyze）。"""
    ans = []
    for u in uids:
        it = items[u]
        tags = [t for t, _ in C.presentations(it)]
        row = []
        for t in tags:
            r = by[key][u][t]
            row.append(None if r["letter_mass"] < A.MASS_MIN else r["pick"])
        ans.append(row)
    return ans


def common_uids(items, meta, D, key):
    ok = None
    for n, by in D.items():
        s = {u for u, it in items.items() if it["key"] == key and all(t in by[key].get(u, {}) for t, _ in C.presentations(it))}
        ok = s if ok is None else ok & s
    return sorted(ok)


def rng_for(label, seed=SEED_BOOT):
    return np.random.default_rng([seed, zlib.crc32(label.encode())])


def prep(cell):
    """每题预取：TRUE 方案、点预测捷径方案（单方案策略，含位置类）。"""
    ti = cell.S.index(C.TRUE)
    tp, sp = [], []
    for i, it in enumerate(cell.items):
        tp.append([pl for _, pl in cell.plans[i][ti]])
        pts = []
        for m, s in enumerate(cell.S):
            if s == C.TRUE or not cell.plans[i][m]:
                continue
            if len(cell.plans[i][m]) == 1 and not (s != C.TRUE and not cell.items[i]["pred"].get(s) and not C.is_pos(s)):
                pts.append(cell.plans[i][m][0][1])
        sp.append(pts)
    cell.tp, cell.sp = tp, sp
    return cell


def comps(cell, ans):
    """每题三个分量（呈现内容层面，对呈现顺序不敏感）：
    只用三次呈现全部有效的题（complete-case；有格式错误的题记 NaN——否则有效呈现少会机械抬高 T/S 命中）。
    T = 全部落在 TRUE 方案上；S = 全部落在某条「点预测」捷径上、且不是 T；X = 不是 T 也不是 S、且三次内容不一致（乱度，「更乱」判据）；余下 N = 1−T−S−X（内容一致但不在任何方案上）。T/S/X/N 互斥且和为 1。
    → (T, S, X, fmt_rate) 各 (I,)"""
    content = cell.to_content(ans)
    I = len(ans)
    T = np.full(I, np.nan); S = np.full(I, np.nan); X = np.full(I, np.nan)
    for i, row in enumerate(content):
        got = [(p, c) for p, c in enumerate(row) if c is not None]
        if len(got) < len(row):
            continue
        t = any(all(pl[p] == c for p, c in got) for pl in cell.tp[i])
        s = (not t) and any(all(pl[p] == c for p, c in got) for pl in cell.sp[i])
        T[i], S[i] = float(t), float(s)
        X[i] = float((not t) and (not s) and len({c for _, c in got}) > 1)   # 与 T/S 互斥：不是 T、不是 S、且内容不一致
    flat = [a for row in ans for a in row]
    return T, S, X, sum(a is None for a in flat) / max(1, len(flat))


def selftest(cell, ans):
    """T 率须等于 exp021 agreement 的 TRUE 命中率（无效题全为空时才严格相等 → 只在无 None 作答时断言）。"""
    if any(a is None for row in ans for a in row):
        return
    T, _, _, _ = comps(cell, ans)
    ag = C.agreement(cell, ans)
    assert abs(np.nanmean(T) - ag["TRUE"]) < 5e-4, (np.nanmean(T), ag["TRUE"])


def follow(cell, s, i):
    """第 i 题全按策略 s（唯一方案）作答；无单方案 → None。"""
    m = cell.S.index(s)
    if len(cell.plans[i][m]) != 1:
        return None
    pl = cell.plans[i][m][0][1]
    if s != C.TRUE and (any(pl == t for t in cell.tp[i]) or pl not in cell.sp[i]):
        return None      # 与 TRUE 同答案、或不是 comps 认的点预测捷径 → 不替换（与 S 分量同一定义）
    return [cell.pres[i][p][1].index(pl[p]) for p in range(len(pl))]


def boot(d, B, rng):
    d = d[~np.isnan(d)]
    ix = rng.integers(0, len(d), (B, len(d)))
    m = d[ix].mean(1)
    return float(d.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def delta(A_, B_, B, rng):
    """A_、B_：(I,) 已聚合；配对丢无效题 → (pt, lo, hi, n)。"""
    ok = ~np.isnan(A_) & ~np.isnan(B_)
    d = (A_ - B_)[ok]
    ix = rng.integers(0, len(d), (B, len(d)))
    m = d[ix].mean(1)
    return float(d.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)), int(ok.sum())


def verdict(dT, dS, dX):
    """三个 (pt, lo, hi, n)。顺序：并升 → 向TRUE → 向捷径 → 更乱 → 未见变化 → 判不了。"""
    to_t = dT[1] > 0 and dT[0] >= MIN_EFF and dS[2] < MIN_EFF
    to_s = dS[1] > 0 and dS[0] >= MIN_EFF and dT[2] < MIN_EFF
    if dT[1] > 0 and dT[0] >= MIN_EFF and dS[1] > 0 and dS[0] >= MIN_EFF:
        return "判不了·两向并升"
    if to_t:
        return "向TRUE靠拢"
    if to_s:
        return "向表内捷径靠拢"
    if dX[1] > 0 and dX[0] >= MIN_EFF and dT[0] < MIN_EFF and dS[0] < MIN_EFF:
        return "更乱"
    if all(-EQ_BAND < x[1] and x[2] < EQ_BAND and abs(x[0]) < MIN_EFF for x in (dT, dS, dX)):
        return "未见变化"
    return "判不了"


DIR = {"向TRUE靠拢": "T", "向表内捷径靠拢": "S", "更乱": "X"}


def agg(vs):
    return np.mean(np.stack(vs), 0) if len(vs) > 1 else vs[0]     # NaN 传播：任一种子在该题有格式错误 → 该题整体缺失（两边同丢）


def primary(out, res, partial=False):
    names = ["B0"] + [n for v in SEEDS.values() for n in v]
    names = [n for n in names if (Path(out) / f"{n}_logit.jsonl").exists()]
    if not partial:
        assert set(names) == set(EXPECT), f"条件不齐：缺 {set(EXPECT) - set(names)}（冻结后正式分析必须 9 个条件齐；测通路用 --partial）"
    items, meta, D = load(out, names)
    R = {}
    for key in CELLS:
        uids = common_uids(items, meta, D, key)
        cell = prep(C.Cell([items[u] for u in uids], meta[key]["strategies"]))
        V, fmt, cl = {}, {}, {}
        for n in names:
            a = rows(items, meta, D[n], key, uids)
            selftest(cell, a)
            T, S, X, f = comps(cell, a)
            V[n], fmt[n] = (T, S, X), round(f, 3)
            v = C.classify(cell, a)
            cl[n] = dict(verdict=v["verdict"], cat=v["cat"], delta=v.get("delta"), eps=v.get("eps"), best=v.get("best"), fmt=v["fmt_rate"])
        cur = dict(n_items=len(uids), fmt=fmt, labels=cl,
                   rates={n: [round(float(np.nanmean(x)), 3) for x in V[n]] for n in names},
                   n_valid={n: int((~np.isnan(V[n][0])).sum()) for n in names},
                   headroom=dict(to_true=round(1 - float(np.nanmean(V["B0"][0])), 3), to_shortcut=round(1 - float(np.nanmean(V["B0"][1])), 3)))

        def cmp(label, As, Bs):
            hA = [n for n in As if n in V]; hB = [n for n in Bs if n in V]
            if not hA or not hB:
                return None
            rng = rng_for(f"{key}|{label}")
            ds = [delta(agg([V[n][k] for n in hA]), agg([V[n][k] for n in hB]), BOOT, rng) for k in range(3)]
            per = {n: [round(float(np.nanmean(V[n][k] - agg([V[x][k] for x in hB]))), 3) for k in range(3)] for n in hA}
            return dict(seeds=hA, dT=[round(x, 3) for x in ds[0][:3]], dS=[round(x, 3) for x in ds[1][:3]], dX=[round(x, 3) for x in ds[2][:3]],
                        n_pair=ds[0][3], verdict=(verdict(*ds) if ds[0][3] >= N_MIN else "判不了·有效题不足"), per_seed=per,
                        fmt_ok=all(fmt[n] <= FMT_GATE for n in hA + hB))

        cur["M_vs_B0"] = cmp("M_vs_B0", SEEDS["M"], ["B0"])
        cur["C1_vs_B0"] = cmp("C1_vs_B0", SEEDS["C1"], ["B0"])
        cur["C0_vs_B0"] = cmp("C0_vs_B0", SEEDS["C0"], ["B0"])
        cur["M_vs_C0"] = cmp("M_vs_C0", SEEDS["M"], SEEDS["C0"])
        R[key] = cur
    Path(res).mkdir(parents=True, exist_ok=True)
    json.dump(R, open(Path(res) / "primary.json", "w"), ensure_ascii=False, indent=1)
    L = ["| 格 | 题 | 有效率(格式错) | M−B0 ΔT [CI] | ΔS | ΔX(乱度) | 判 | 每种子 [T,S,X] | C1−B0 判 | C0−B0 判 | M−C0 判 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    f = lambda x: f"{x[0]:+.2f} [{x[1]:+.2f},{x[2]:+.2f}]"
    for k, c in R.items():
        m = c["M_vs_B0"]
        vv = lambda z: z["verdict"] if z else "—"
        L.append(f"| {k} | {c['n_items']} | {c['fmt']} | {f(m['dT']) if m else '—'} | {f(m['dS']) if m else '—'} | {f(m['dX']) if m else '—'} | {vv(m)} | {m['per_seed'] if m else ''} | {vv(c['C1_vs_B0'])} | {vv(c['C0_vs_B0'])} | {vv(c['M_vs_C0'])} |")
    (Path(res) / "primary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


def calib_noise(cell, b0, m_chaos, m_fmt, dB, rng, reps=20):
    """额外噪声 δn：使「B0 + 额外 δn 噪声」的乱度均值最接近 M 实测乱度（只加不减；M 不比 B0 乱则 0）。"""
    x0 = float(np.nanmean(comps(cell, b0)[2]))
    if m_chaos <= x0:
        return 0.0
    best, bd = 0.0, 9.0
    for dn in (0.0, 0.05, 0.1, 0.2, 0.3, 0.4):
        xs = np.mean([np.nanmean(comps(cell, noisy(cell, b0, dn, 0.0, rng))[2]) for _ in range(reps)])
        if abs(xs - m_chaos) < bd:
            best, bd = dn, abs(xs - m_chaos)
    return best


def noisy(cell, ans, dn, fm, rng, idx=None):
    """每次呈现以 dn 概率改成均匀随机选项、以 fm 概率记格式错误；idx = 这些行对应的题序（默认 0..）。"""
    K = [len(it["options"]) for it in cell.items]
    idx = range(len(ans)) if idx is None else idx
    return [[None if (x is None or rng.random() < fm) else (int(rng.integers(0, K[i])) if rng.random() < dn else x) for x in row] for i, row in zip(idx, ans)]


def floor(out, res, reps=200, B=300):
    """Q3：对「整题替换 + 随机翻转」这一替代式的模拟功效（不是一般意义的模拟功效）。
    底 = B0 真实作答；一部分题（比例 f）改成 TRUE / 该格 B0 最优点预测捷径的作答（被替换的行同样叠 B0 水平噪声 δ̂_B0）；
    全体再叠额外噪声 δn（使 f=0 时的乱度与 M 实测乱度相当）与 M 实测的额外格式错误；3 个独立噪声副本聚合（模拟 3 种子）后按主终点同一条 verdict 判。
    f=0 时三个方向的误报率各自报；某方向误报 > FA_MAX → 该格该方向作废。能在 ≥80% 重复里判对方向的最小 f = f*；> FLOOR_MAX 或不存在 → 看不清。"""
    names = ["B0"] + [n for n in SEEDS["M"] if (Path(out) / f"{n}_logit.jsonl").exists()]
    items, meta, D = load(out, names)
    prim = json.load(open(Path(res) / "primary.json"))
    F = {}
    for key in CELLS:
        uids = common_uids(items, meta, D, key)
        cell = prep(C.Cell([items[u] for u in uids], meta[key]["strategies"]))
        rng = rng_for(f"floor|{key}", 20261209)
        b0 = rows(items, meta, D["B0"], key, uids)
        TB, SB, XB, fB0 = comps(cell, b0)
        ms = [comps(cell, rows(items, meta, D[n], key, uids)) for n in names[1:]]
        m_chaos = float(np.mean([np.nanmean(x[2]) for x in ms])) if ms else float(np.nanmean(XB))
        m_fmt = float(np.mean([x[3] for x in ms])) if ms else fB0
        dB = prim[key]["labels"]["B0"].get("delta")
        dB = 0.1 if dB is None else float(dB)
        dn = calib_noise(cell, b0, m_chaos, m_fmt, dB, rng)
        fm = max(0.0, m_fmt - fB0)
        # 最优点预测捷径：B0 上与该捷径一致的题最多的
        pts = [s for m, s in enumerate(cell.S) if s != C.TRUE and sum(len(cell.plans[i][m]) == 1 for i in range(len(uids))) > 0.5 * len(uids)]
        def s_rate(sn):
            m = cell.S.index(sn)
            return float(np.mean([len(cell.plans[i][m]) == 1 and cell.plans[i][m][0][1] not in cell.tp[i] and all(
                c is None or cell.plans[i][m][0][1][p] == c for p, c in enumerate(r)) for i, r in enumerate(cell.to_content(b0))]))
        sc = max(pts, key=s_rate) if pts else None
        plant = {"TRUE": [follow(cell, C.TRUE, i) for i in range(len(uids))], "SHORT": [follow(cell, sc, i) if sc else None for i in range(len(uids))]}
        repl = {k: round(sum(v is not None for v in plant[k]) / len(uids), 3) for k in plant}
        c = dict(replaceable_share=repl, noise_delta_extra=dn, fmt_extra=round(fm, 3), noise_delta_b0=round(dB, 3), shortcut=sc, power={}, fa={}, flag={},
                 m_chaos=round(m_chaos, 3), b0_chaos=round(float(np.nanmean(XB)), 3))
        labs0 = defaultdict(int)
        for tgt in ("TRUE", "SHORT"):
            c["power"][tgt] = {}
            for f in FLOOR_GRID:
                hits = 0
                for _ in range(reps):
                    sel = rng.random(len(uids)) < f
                    base = [(plant[tgt][i] if (sel[i] and plant[tgt][i] is not None) else b0[i]) for i in range(len(uids))]
                    # 被替换的行补上 B0 水平的呈现噪声（原 B0 行已自带）
                    base = [noisy(cell, [r], dB, 0.0, rng, [i])[0] if (sel[i] and plant[tgt][i] is not None) else r for i, r in enumerate(base)]
                    vs = [comps(cell, noisy(cell, base, dn, fm, rng)) for _ in range(3)]
                    A3 = [agg([v[k] for v in vs]) for k in range(3)]
                    ds = [delta(A3[k], (TB, SB, XB)[k], B, rng) for k in range(3)]
                    lab = verdict(*ds)
                    if f == 0.0:
                        labs0[(tgt, lab)] += 1
                    hits += lab == ("向TRUE靠拢" if tgt == "TRUE" else "向表内捷径靠拢")
                c["power"][tgt][f] = hits / reps
            ok = [f for f in FLOOR_GRID if f > 0 and c["power"][tgt][f] >= POWER]
            fs = min(ok) if ok else None
            fa = c["power"][tgt][0.0]        # f=0 时被判成「想要的方向」的比例 = 该方向误报率
            c["fa"][tgt] = fa
            c["flag"][tgt] = "作废(f=0误报>.05)" if fa > FA_MAX else ("看不清" if (fs is None or fs > FLOOR_MAX) else "可看")
            c.setdefault("floor", {})[tgt] = fs
        c["f0_labels"] = {f"{k[0]}|{k[1]}": int(v) for k, v in labs0.items()}
        F[key] = c
        print(key, c["floor"], c["fa"], c["flag"], "dn=", dn, flush=True)
    json.dump(F, open(Path(res) / "floor.json", "w"), ensure_ascii=False, indent=1)


def gates(res):
    """把预登记的门槛写成代码 → gates.json / gates.md（最终标签只看这个文件）。"""
    P = json.load(open(Path(res) / "primary.json"))
    Fl = json.load(open(Path(res) / "floor.json"))
    out = {"cells": {}, "overall": {}}
    for k, c in P.items():
        m = c["M_vs_B0"]
        if not m:
            continue
        lab = m["verdict"]
        d = DIR.get(lab)
        e = dict(label=lab, floor_flag=Fl.get(k, {}).get("flag"), fmt_ok=m["fmt_ok"], headroom=c["headroom"])
        ok = False
        if d in ("T", "S"):
            comp = {"T": 0, "S": 1}[d]
            sg = [v[comp] for n, v in m["per_seed"].items() if n.startswith("M")]
            e["seed_gate"] = sum((x > 0 if d == "T" else x > 0) and abs(x) >= SEED_MIN for x in sg) >= 2   # 两个方向的分量 Δ 都要为正（T 升 / S 升）
            fl = e["floor_flag"] and e["floor_flag"].get("TRUE" if d == "T" else "SHORT") == "可看" if isinstance(e["floor_flag"], dict) else False
            room = c["headroom"]["to_true" if d == "T" else "to_shortcut"] >= MIN_EFF
            ok = e["seed_gate"] and fl and m["fmt_ok"] and room
            e["eligible_checks"] = dict(seed=e["seed_gate"], floor=fl, fmt=m["fmt_ok"], headroom=room)
        e["qualifies"] = bool(ok)
        e["dir"] = d
        e["vs_C0"] = (c.get("M_vs_C0") or {}).get("verdict")
        out["cells"][k] = e
    for d, name in (("T", "向TRUE靠拢"), ("S", "向表内捷径靠拢")):
        comp = {"T": "dT", "S": "dS"}[d]
        n_ok = [k for k, e in out["cells"].items() if e["qualifies"] and e["dir"] == d]
        other = "S" if d == "T" else "T"
        # 反例：其它方向单格成立；或本方向分量显著反向下降（上界 < −MIN_EFF）
        n_opp = [k for k, e in out["cells"].items() if (e["qualifies"] and e["dir"] == other) or
                 (P[k]["M_vs_B0"] and P[k]["M_vs_B0"][comp][2] < -MIN_EFF)]
        n_c0 = [k for k in n_ok if out["cells"][k]["vs_C0"] == name]
        denom = [k for k, e in out["cells"].items() if e.get("floor_flag") and all(v != "作废(f=0误报>.05)" for v in e["floor_flag"].values())
                 and all(e["headroom"][h] >= MIN_EFF for h in ("to_true", "to_shortcut"))]
        out["overall"][name] = dict(cells=n_ok, opposite=n_opp, vs_C0_same=n_c0, denominator_cells=denom,
                                    n_a_cells=[k for k, e in out["cells"].items() if e["headroom"]["to_true" if d == "T" else "to_shortcut"] < MIN_EFF],
                                    M整体=(len(n_ok) >= 3 and not n_opp), 归因于信念训练=(len(n_ok) >= 3 and not n_opp and len(n_c0) >= 3))
    json.dump(out, open(Path(res) / "gates.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(out["overall"], ensure_ascii=False, indent=1))


def validate(out):
    """冻结前判据校验（只用 B0 数据）：全 TRUE 假答题者 / 均匀随机 / B0+噪声 的 T、S、X 与 verdict。"""
    items, meta, D = load(out, ["B0"])
    rng = np.random.default_rng(1)
    rows_ = []
    for key in CELLS:
        uids = common_uids(items, meta, D, key)
        cell = prep(C.Cell([items[u] for u in uids], meta[key]["strategies"]))
        b0 = rows(items, meta, D["B0"], key, uids)
        trues = [follow(cell, C.TRUE, i) or b0[i] for i in range(len(uids))]
        K = [len(it["options"]) for it in cell.items]
        rand = [[int(rng.integers(0, K[i])) for _ in r] for i, r in enumerate(b0)]
        TB, SB, XB, _ = comps(cell, b0)
        ok_ = ~np.isnan(TB)
        assert (TB[ok_] + SB[ok_] + XB[ok_] <= 1).all(), key      # T/S/X 互斥（余下为 N）
        r = {"B0": [np.nanmean(x) for x in (TB, SB, XB)]}
        for nm, a in (("全TRUE", trues), ("随机", rand)):
            T, S, X, _ = comps(cell, a)
            r[nm] = [np.nanmean(x) for x in (T, S, X)]
            r[nm + "_判"] = verdict(*[delta(v, w, 500, rng) for v, w in zip((T, S, X), (TB, SB, XB))])
        fa = defaultdict(int)
        for _ in range(50):
            vs = [comps(cell, noisy(cell, b0, 0.2, 0.0, rng)) for _ in range(3)]
            fa[verdict(*[delta(agg([v[k] for v in vs]), (TB, SB, XB)[k], 300, rng) for k in range(3)])] += 1
        r["B0+δ.2噪声_判分布(50次)"] = dict(fa)
        assert r["随机_判"] in ("更乱", "判不了", "未见变化"), (key, r["随机_判"])
        assert not any(k in ("向TRUE靠拢", "向表内捷径靠拢") for k in r["B0+δ.2噪声_判分布(50次)"]), (key, r)
        rows_.append((key, r))
        print(key, {k: ([round(float(z), 2) for z in v] if isinstance(v, list) else v) for k, v in r.items()}, flush=True)
    return rows_


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", default=None)
    ap.add_argument("--partial", action="store_true", help="只测通路：允许条件不齐")
    ap.add_argument("--what", choices=["primary", "floor", "gates", "all", "validate"], default="all")
    a = ap.parse_args()
    a.out = str(Path(a.out).expanduser())
    if "smoke" in a.out:
        sys.exit("拒绝：冒烟输出不进分析（见 readme §六）")
    if a.what == "validate":
        validate(a.out)
        sys.exit(0)
    a.res = str(Path(a.res).expanduser())
    if a.what in ("primary", "all"):
        primary(a.out, a.res, a.partial)
    if a.what in ("floor", "all"):
        floor(a.out, a.res)
    if a.what in ("gates", "all"):
        gates(a.res)
