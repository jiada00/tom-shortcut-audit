"""exp014a 机械判定：所有结论只从这里出（readme §8）。
用法：
  judge.py --selftest                      合成用例自检（门槛恰好、控制失败、缺种子、C2 缺席、两套控制门）
  judge.py --root <dir> [--out report.json]
结果目录布局：<root>/<cond>_s<seed>/<set>_<o|s>.jsonl，set ∈ val（0a-v4/val.jsonl）、val2、disc、act、q4cmmlu、q4gsm8k
  （o=原顺序卷，s=换序卷；行 = eval_run.py 输出，q4 行 = {key, correct}）。B0 放 B0_s0。
控制门（maintainer 定，readme §8.2）：判定用现实「相对 B0 非劣（M−B0 下界 > −.03）且绝对 ≥ .90」，在场 ≥ .90、信息完整 ≥ .80；
字面的现实 ≥ .95 照算，只作描述（literal_pass），不进判定。调参集选检查点的门不变（select_ckpt，字面）。
"""
from __future__ import annotations
import argparse, json, sys
from collections import defaultdict
from pathlib import Path
import numpy as np

B_BOOT, NP_SEED = 10000, 20261203
THR = dict(q1_abs=.60, q1_gain=.30, q2_b0=.20, q2_ctrl=.15, excl=.10, q4=-.03, tmpl=.10,
           real=.95, pres=.90, full=.80, noninf_real=.90, noninf_margin=-.03)


# ---------- 统计原语 ----------
def boot(a: dict, b, fam: dict, B=B_BOOT, seed=NP_SEED):
    """a、b：{unit: value}（b 可为常数或 None=0）。按家族有放回重采样的差值。
    返回 dict(pt, lo, hi, p1(差≤0 的单侧 p), p_ge(差≥0), p2, n)。"""
    units = sorted(a)
    if isinstance(b, dict):
        units = [u for u in units if u in b]
        d = np.array([a[u] - b[u] for u in units], float)
    else:
        d = np.array([a[u] - (b or 0.0) for u in units], float)
    fs = sorted({fam[u] for u in units})
    fi = {f: i for i, f in enumerate(fs)}
    idx = np.array([fi[fam[u]] for u in units])
    fsum = np.bincount(idx, weights=d, minlength=len(fs))
    fn = np.bincount(idx, minlength=len(fs)).astype(float)
    rng = np.random.default_rng(seed)
    cnt = rng.multinomial(len(fs), [1 / len(fs)] * len(fs), size=B)
    ds = (cnt @ fsum) / (cnt @ fn)
    ds.sort()
    pt = float(d.mean())
    lo, hi = float(ds[int(.025 * B)]), float(ds[int(.975 * B) - 1])
    p1 = (float((ds <= 0).sum()) + 1) / (B + 1)
    pg = (float((ds >= 0).sum()) + 1) / (B + 1)
    return dict(pt=pt, lo=lo, hi=hi, p1=p1, p_ge=pg, p2=min(1.0, 2 * min(p1, pg)), n=len(units))


def holm(ps: dict) -> dict:
    """ps：{名: p}；返回 Holm 校正后 p。"""
    order = sorted(ps, key=ps.get)
    out, run = {}, 0.0
    m = len(order)
    for i, k in enumerate(order):
        run = max(run, min(1.0, (m - i) * ps[k]))
        out[k] = run
    return out


def mean_dicts(ds: list[dict]) -> dict:
    u = set.intersection(*[set(d) for d in ds]) if ds else set()
    return {k: sum(d[k] for d in ds) / len(ds) for k in u}


# ---------- 检查点选择（调参集） ----------
CAND_STEPS = (800, 1600, 2400, 3200, 4000, 4800, 5226)  # 候选检查点（微批数），maintainer 定：每 800 一个，含末点


# B0 调参集（pool_tune，1699 题）控制分，N0 选步门用（maintainer 授权修订，见 readme 修订记录）。
# 来源 $TOMAUDIT_CACHE/exp014/s1/tune_b0.jsonl，sha256 61a5b6fa2ab768fde7a3fa78a3c4c4fa488ecb21933f90fda0f6636a89da9cf6
B0_TUNE = dict(real=1.0, pres=0.7064676616915423, full=0.5534591194968553)  # n = 506 / 402 / 159


def select_ckpt(cands: list[dict], group: str = ""):
    """cands：[{step, pair, real, pres, full}]。控制门不过的步不选；成对最高；并列取较早；无合格 → None。
    门：字面（现实 ≥ .95、在场 ≥ .90、信息完整 ≥ .80）；N0 例外（12-04 修订）：三项各自 ≥ B0 调参集同项 − .03。"""
    cands = [c for c in cands if c["step"] in CAND_STEPS]  # 400 存的其余点不参选
    if group == "N0":
        m = abs(THR["noninf_margin"])
        ok = [c for c in cands if all(c[k] >= B0_TUNE[k] - m - 1e-9 for k in ("real", "pres", "full"))]
    else:
        ok = [c for c in cands if c["real"] >= THR["real"] and c["pres"] >= THR["pres"] and c["full"] >= THR["full"]]
    if not ok:
        return None
    best = max(c["pair"] for c in ok)
    return min((c for c in ok if c["pair"] == best), key=lambda c: c["step"])["step"]


# ---------- 判定（纯函数：吃已聚合的单位表） ----------
def noninf_real(lo: float, absval: float) -> bool:
    """现实控制非劣门：下界严格 > −.03，绝对值 ≥ .90（含等号）。"""
    return lo > THR["noninf_margin"] and absval >= THR["noninf_real"]


def decide(U: dict, FAM: dict, nseeds: dict, B=B_BOOT) -> dict:
    """U[cond][metric] = {unit: value}（已对原/换序卷等权平均、对有效种子取均值）；
    FAM[metric] = {unit: family}；nseeds[cond] = 有效种子数。"""
    R: dict = {"gate_mode": "noninf（现实非劣门，判定）；literal 仅描述"}
    usable = lambda c: c in U and nseeds.get(c, 0) >= (1 if c == "B0" else 2)
    R["unexplainable"] = sorted(c for c in U if not usable(c))
    if not usable("B0"):
        R["error"] = "B0 缺失"
        return R

    def d(a, b, metric, **kw):
        return boot(U[a][metric], U[b][metric] if isinstance(b, str) else b, FAM[metric], B=B, **kw)

    # 控制门（对每个训练组，val2 控制题）
    ctrl = {}
    for c in [x for x in U if x != "B0" and usable(x)]:
        m = lambda k: float(np.mean(list(U[c][k].values())))
        g = dict(real=m("cr"), pres=m("cp"), full=m("cf"))
        g["literal_pass"] = g["real"] >= THR["real"] and g["pres"] >= THR["pres"] and g["full"] >= THR["full"]
        dr = d(c, "B0", "cr")
        g["real_vs_b0"] = dr
        if c == "N0":  # 12-04 修订：N0 三项各自相对 B0 非劣（下界严格 > −.03），不要求绝对值
            g["pres_vs_b0"], g["full_vs_b0"] = d(c, "B0", "cp"), d(c, "B0", "cf")
            g["pass"] = all(g[k]["lo"] > THR["noninf_margin"] + 1e-9 for k in ("real_vs_b0", "pres_vs_b0", "full_vs_b0"))
        else:
            g["pass"] = noninf_real(dr["lo"], g["real"]) and g["pres"] >= THR["pres"] and g["full"] >= THR["full"]
        ctrl[c] = g
    R["control"] = ctrl

    # Q1：M，不过则 C1；都不过 → 无主组
    q1 = {}
    for c in ("M", "C1"):
        if usable(c) and "q1" in U[c]:
            r = d(c, "B0", "q1")
            r["abs"] = float(np.mean(list(U[c]["q1"].values())))
            r["pass"] = r["abs"] >= THR["q1_abs"] and r["pt"] >= THR["q1_gain"] and r["lo"] > 0
            q1[c] = r
    R["q1"] = q1
    main = "M" if q1.get("M", {}).get("pass") else ("C1" if q1.get("C1", {}).get("pass") else None)
    R["main_group"] = main
    ps, raw = {}, {}
    if main:
        # Q2
        parts = {
            "main_vs_B0": d(main, "B0", "main"), "main_vs_C0": d(main, "C0", "main") if usable("C0") else None,
            "main_vs_N0": d(main, "N0", "main") if usable("N0") else None,
            "disc_vs_B0": d(main, "B0", "disc"), "disc_vs_C0": d(main, "C0", "disc") if usable("C0") else None,
        }
        R["q2_parts"] = parts
        miss = [k for k, v in parts.items() if v is None]
        need = dict(main_vs_B0=THR["q2_b0"], main_vs_C0=THR["q2_ctrl"], main_vs_N0=THR["q2_ctrl"], disc_vs_B0=1e-12, disc_vs_C0=1e-12)
        if miss:
            R["q2"] = "未检验（缺对照 %s）" % ",".join(miss)
            if "main_vs_N0" in miss:  # maintainer：N0 对照近随机漂移、不能当干净对照，如实报告；各差值作描述单报
                R["q2"] = "未检验：N0 对照近随机漂移、不能当干净对照（缺对照 %s）" % ",".join(miss)
                if "N0" in U and "main" in U["N0"]:
                    R["q2_desc_main_vs_N0"] = d(main, "N0", "main")  # 描述，不进判定
            ps["Q2"] = 1.0
        else:
            ps["Q2"] = max(v["p1"] for v in parts.values())
            raw["q2_pts_ok"] = all(parts[k]["pt"] >= need[k] for k in need)
        # 可排除
        if parts["main_vs_C0"] is not None:
            c0b0 = d("C0", "B0", "main")
            R["c0_minus_b0"] = c0b0
            leak = c0b0["pt"] >= THR["excl"] and c0b0["lo"] > 0
            raw["excl"] = parts["main_vs_C0"]["hi"] < THR["excl"] and not leak
    else:
        R["q2"] = "不做确认性 Q2（无主组：Q1 不成立）"
    # QM
    if usable("M") and usable("C1") and "act" in U["M"]:
        qm = d("M", "C1", "act")
        R["qm_raw"] = qm
        ps["QM"] = qm["p2"]
    # Q3
    if usable("C2") and usable("C1"):
        q3 = d("C2", "C1", "main")
        R["q3_raw"] = q3
        ps["Q3"] = q3["p1"]
    else:
        ps["Q3"] = 1.0
        R["q3"] = "未检验（C2 缺席）"
    adj = holm(ps)
    R["holm_p"] = adj
    if main and "q2_pts_ok" in raw:
        if raw["q2_pts_ok"] and adj["Q2"] < .05:
            R["q2"] = "达标"
        elif raw.get("excl"):
            R["q2"] = "可排除有意义迁移（相对 C0 增益 < .10）"
        else:
            R["q2"] = "证据不足"
        if ctrl.get(main) and not ctrl[main]["pass"]:
            R["q2_note"] = "主组控制不过：未满足综合标准（不得写成没有迁移）；迁移差照报"
        # 钻模板
        if q1.get(main, {}).get("pass") and R["q2"].startswith("可排除"):
            fl = {u: U[main]["flip"][u] - U[main]["hold"][u] for u in U[main]["flip"]}
            t = boot(fl, 0.0, FAM["flip"], B=B)
            R["template_stat"] = t
            R["template"] = bool(t["pt"] >= THR["tmpl"] and t["lo"] > 0)
    if "qm_raw" in R:
        q = R["qm_raw"]
        R["qm"] = ("多任务更好" if q["lo"] > 0 and adj["QM"] < .05 else
                   "反向（C1 更好）" if q["hi"] < 0 and adj["QM"] < .05 else "证据不足")
    if "q3_raw" in R:
        q = R["q3_raw"]
        R["q3"] = "理由配置更好" if q["lo"] > 0 and adj["Q3"] < .05 else "证据不足"
    # Q4：每组 vs B0，两项分别判
    q4 = {}
    for c in [x for x in U if x != "B0" and usable(x)]:
        row = {}
        for bm in ("q4cmmlu", "q4gsm8k"):
            if bm in U[c] and bm in U["B0"]:
                r = d(c, "B0", bm)
                r["verdict"] = "非劣" if r["lo"] > THR["q4"] else ("实质退步" if r["hi"] < THR["q4"] else "证据不足")
                row[bm] = r
        if row:
            row["不退步"] = all(v["verdict"] == "非劣" for v in row.values() if isinstance(v, dict)) and len(row) == 2
            q4[c] = row
    R["q4"] = q4
    return R


# ---------- I/O：把评测输出聚合成 U ----------
def _units(items: dict, rows: dict, kind: str) -> dict:
    """items/rows 见 stats.load；返回 {unit: 0/1}。"""
    g = defaultdict(dict)
    for k, r in rows.items():
        it = items.get(k)
        if it is None:
            continue
        q, v = it["qkind"], it["version"]
        if kind in ("pair", "act") and q == ("belief" if kind == "pair" else "act"):
            g[(it["shell"], it["pair_id"])][v] = int(r["correct"])
        elif kind in ("disc", "flip", "hold") and q == "disc":
            g[it["pair_id"]][v] = int(r["correct"])
        elif kind.startswith("ctrl_") and q == kind:
            g[k][v] = int(r["correct"])
    out = {}
    for u, v in g.items():
        if kind in ("pair", "act"):
            if "x" in v and "y" in v:
                out[u] = v["x"] & v["y"]
        elif kind == "disc":
            if len(v) == 4:
                out[u] = int(all(v.values()))
        elif kind == "flip":
            if len(v) == 4:
                out[u] = v["x"] & v["y"]
        elif kind == "hold":
            if len(v) == 4:
                out[u] = ((v["x"] & v["xp"]) + (v["y"] & v["yp"])) / 2
        else:
            out[u] = list(v.values())[0]
    return out


def load_root(root: Path, items_dir: Path, s5_items: Path | None = None):
    """s5_items：S5 模式（s5_prep.py 切出的题集目录）：val=0a 封存 Q1 行，m0a=0a 封存 mislead 行（主卷），val2/disc/act=sealed2 对应部分。"""
    from common import read_jsonl
    import re
    spec = {  # metric: (集合, 题型 kind, 过滤)
        "q1": ("val", "pair", lambda i: i["type"] in ("see", "early", "tell", "override", "space_scope", "time_clock") and i["shell"] != "table"),
        "main": ("val2", "pair", lambda i: True), "disc": ("disc", "disc", lambda i: True),
        "flip": ("disc", "flip", lambda i: True), "hold": ("disc", "hold", lambda i: True),
        "act": ("act", "act", lambda i: i["type"] == "mislead"),
        "cr": ("val2", "ctrl_reality", lambda i: True), "cp": ("val2", "ctrl_present", lambda i: True),
        "cf": ("val2", "ctrl_fullinfo", lambda i: True),
    }
    ipath = {"val": items_dir / "0a-v4" / "val.jsonl", "val2": items_dir / "lora" / "data" / "val2.jsonl",
             "disc": items_dir / "lora" / "data" / "val2_disc.jsonl", "act": items_dir / "lora" / "data" / "valact.jsonl"}
    if s5_items is not None:  # S5：Q1 与主卷（mislead）取 0a 封存，控制/判别/行动取 sealed2；主卷同 S4 口径只含非 table 外壳
        ipath = {"val": s5_items / "s0a_q1.jsonl", "m0a": s5_items / "s0a_main.jsonl", "val2": s5_items / "val2.jsonl",
                 "disc": s5_items / "disc.jsonl", "act": s5_items / "act.jsonl"}
        spec["main"] = ("m0a", "pair", lambda i: i["shell"] != "table")
    items = {}
    for s, p in ipath.items():
        items[s] = {f"{i['shell']}|{i['pair_id']}|{i['version']}|{i['qkind']}": i for i in read_jsonl(p)}
    per = defaultdict(lambda: defaultdict(dict))   # cond -> seed -> metric -> {unit: value}
    FAM = defaultdict(dict)
    for d in sorted(root.iterdir()):
        m = re.fullmatch(r"([A-Za-z0-9]+)_s(\d+)", d.name)
        if not m or not d.is_dir():
            continue
        cond, seed = m.group(1), int(m.group(2))
        for metric, (s, kind, flt) in spec.items():
            vols = []
            for o in ("o", "s"):
                f = d / f"{s}_{o}.jsonl"
                if f.exists():
                    rows = {r["key"]: r for r in read_jsonl(f)}
                    sub = {k: v for k, v in items[s].items() if flt(v)}
                    vols.append(_units(sub, rows, kind))
            if vols:
                per[cond][seed][metric] = mean_dicts(vols)
                for k, v in items[s].items():
                    u = (v["shell"], v["pair_id"]) if kind in ("pair", "act") else (v["pair_id"] if kind in ("disc", "flip", "hold") else k)
                    FAM[metric][u] = v["family"]
        for bm in ("q4cmmlu", "q4gsm8k"):
            f = d / f"{bm}_o.jsonl"
            if f.exists():
                rows = read_jsonl(f)
                per[cond][seed][bm] = {r["key"]: int(r["correct"]) for r in rows}
                for r in rows:
                    FAM[bm][r["key"]] = r["key"]
    U, ns = {}, {}
    for cond, seeds in per.items():
        U[cond] = {}
        ns[cond] = len(seeds)
        for metric in {m for s in seeds.values() for m in s}:
            U[cond][metric] = mean_dicts([s[metric] for s in seeds.values() if metric in s])
    return U, FAM, ns, per


# ---------- 自检 ----------
def selftest():
    rng = np.random.default_rng(1)
    nf, per = 60, 3

    def mk(p, name):
        return {(f, i): float(rng.random() < p) for f in range(nf) for i in range(per)}
    fam = {(f, i): f for f in range(nf) for i in range(per)}

    def world(m_main=.7, c0=.05, gate_real=.97):
        U = {}
        for c, pm, pd in (("B0", .05, .0), ("C0", c0, .0), ("N0", .05, .0), ("C1", .5, .3), ("M", m_main, .6), ("C2", .55, .3)):
            U[c] = dict(q1=mk(.9 if c in ("M", "C1") else .07, "q1"), main=mk(pm, "m"), disc=mk(pd, "d"),
                        flip=mk(pd + .05, "f"), hold=mk(pd + .05, "h"), act=mk(pm - .05, "a"),
                        cr=mk(gate_real if c != "B0" else .95, "cr"), cp=mk(.99, "cp"), cf=mk(.99, "cf"))
        return U
    FAMS = {k: fam for k in ("q1", "main", "disc", "flip", "hold", "act", "cr", "cp", "cf")}
    # 1 正常：M 达标
    r = decide(world(), FAMS, dict(B0=1, C0=3, N0=3, C1=3, M=3, C2=3), B=1000)
    assert r["main_group"] == "M" and r["q2"] == "达标", r
    # 2 控制失败（现实 .90）：字面门不过，迁移仍报，不得写没有迁移
    r = decide(world(gate_real=.90), FAMS, dict(B0=1, C0=3, N0=3, C1=3, M=3, C2=3), B=1000)
    assert not r["control"]["M"]["pass"] and "控制不过" in r.get("q2_note", ""), r
    # 3 缺种子：M 只有 1 个有效种子 → 不可解释
    r = decide(world(), FAMS, dict(B0=1, C0=3, N0=3, C1=3, M=1, C2=3), B=1000)
    assert "M" in r["unexplainable"] and r["main_group"] in ("C1", None), r
    # 4 C2 缺席：Q3 未检验，Holm 占位 1
    w = world(); del w["C2"]
    r = decide(w, FAMS, dict(B0=1, C0=3, N0=3, C1=3, M=3), B=1000)
    assert r["q3"].startswith("未检验") and r["holm_p"]["Q3"] == 1.0, r
    # 5 控制门：字面只描述；判定 = 非劣。现实 .92 vs B0 .95 → 字面不过
    w = world(gate_real=.92)
    ra = decide(w, FAMS, dict(B0=1, C0=3, N0=3, C1=3, M=3, C2=3), B=1000)
    assert ra["control"]["M"]["literal_pass"] is False and ra["control"]["M"]["pass"] == (
        noninf_real(ra["control"]["M"]["real_vs_b0"]["lo"], ra["control"]["M"]["real"]) and True)
    # 5b 边界：下界恰好 −.03 → 不过（严格 >）；略高过；绝对值恰好 .90 → 过；略低不过
    assert noninf_real(-.03, .95) is False and noninf_real(-.0299999, .95) is True
    assert noninf_real(0.0, .90) is True and noninf_real(0.0, .8999999) is False
    # 6 门槛恰好：M−B0 点估计 .20 的整数构造（用 .2 的确定性差）
    U = world(); U["M"]["main"] = {k: float(((k[0] * 3 + k[1]) % 5) < 1) for k in fam}  # 平均 .2
    U["B0"]["main"] = {k: 0.0 for k in fam}
    r = decide(U, FAMS, dict(B0=1, C0=3, N0=3, C1=3, M=3, C2=3), B=1000)
    assert abs(r["q2_parts"]["main_vs_B0"]["pt"] - .2) < 1e-9
    # 7 Holm
    h = holm(dict(a=.01, b=.02, c=.5))
    assert abs(h["a"] - .03) < 1e-9 and abs(h["b"] - .04) < 1e-9 and h["c"] == .5
    # 8 检查点选择：控制不过不选；并列取较早
    cs = [dict(step=400, pair=.5, real=1, pres=1, full=1), dict(step=800, pair=.9, real=.9, pres=1, full=1),
          dict(step=1200, pair=.8, real=1, pres=1, full=1), dict(step=1600, pair=.8, real=1, pres=1, full=1)]
    cs[2]["step"], cs[3]["step"] = 1600, 2400
    assert select_ckpt(cs) == 1600   # 400、1200 类非候选点不参选；并列取较早
    assert select_ckpt([dict(step=400, pair=.99, real=1, pres=1, full=1), dict(step=800, pair=.5, real=1, pres=1, full=1)]) == 800
    assert select_ckpt([dict(step=400, pair=.5, real=.9, pres=1, full=1)]) is None
    # 9 N0 门（12-04 修订）：选步——三项恰等于 B0−.03 合格；任一低一点不合格；其余组仍走字面门
    b = B0_TUNE
    on = lambda st, pair, d=0.0: dict(step=st, pair=pair, real=b["real"] - .03 + d, pres=b["pres"] - .03 + d, full=b["full"] - .03 + d)
    assert select_ckpt([on(800, .5), on(1600, .7), on(2400, .7, -1e-4)], "N0") == 1600
    assert select_ckpt([on(800, .5, -1e-4)], "N0") is None
    assert select_ckpt([on(800, .5)], "M") is None  # 同数据对非 N0 组仍走字面门
    # 9b 判定——N0 绝对值低于 .90/.80 但相对 B0 非劣 → 过；下界恰 −.03 → 不过
    w = world()
    for k, v in (("cr", .80), ("cp", .70), ("cf", .60)):
        w["N0"][k] = {u: v for u in w["N0"][k]}; w["B0"][k] = {u: v for u in w["B0"][k]}
    rn = decide(w, FAMS, dict(B0=1, C0=3, N0=3, C1=3, M=3, C2=3), B=1000)
    assert rn["control"]["N0"]["pass"] is True and rn["control"]["N0"]["literal_pass"] is False, rn["control"]["N0"]
    w["N0"]["cp"] = {u: .67 for u in w["N0"]["cp"]}  # 差恒 −.03，下界 = −.03 → 不过
    rn = decide(w, FAMS, dict(B0=1, C0=3, N0=3, C1=3, M=3, C2=3), B=1000)
    assert abs(rn["control"]["N0"]["pres_vs_b0"]["lo"] + .03) < 1e-9 and rn["control"]["N0"]["pass"] is False, rn["control"]["N0"]
    print("SELFTEST OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--root")
    ap.add_argument("--out")
    ap.add_argument("--s5-items")
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).parent))
    if a.selftest:
        selftest()
    else:
        here = Path(__file__).resolve().parent
        U, FAM, ns, per = load_root(Path(a.root), here.parent, Path(a.s5_items) if a.s5_items else None)
        R = decide(U, FAM, ns)
        R["per_seed"] = {c: {str(s): {m: (sum(v.values()) / len(v)) for m, v in ms.items()} for s, ms in sd.items()} for c, sd in per.items()}
        txt = json.dumps(R, ensure_ascii=False, indent=1, default=str)
        Path(a.out).write_text(txt) if a.out else print(txt)
