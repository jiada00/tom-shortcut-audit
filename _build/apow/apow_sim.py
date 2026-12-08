"""apow：exp030 加题量 / 加种子 / 特异性 的功效模拟（不跑模型，只用 exp030 已有输出）。
沿用 analyze030.floor() 的噪声模型，但在「内容空间」向量化（每题 3 次呈现的内容三元组 → 预先查表得 T/S/X）。
题量放大 = 把该格 40 题各复制 N 份（自助扩充的极限形式，乐观假设：新题没有新的题间异质性；N=1 须复现 floor.json）。
用法：uv run --no-project --with numpy python _build/apow/apow_sim.py --what {check,scale,seeds,spec,delta} [--reps 100]
输出：$TOMAUDIT_CACHE/apow/<what>.json
"""
from __future__ import annotations

import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import argparse, itertools, json, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, _os.path.join(_TA_ROOT, "_build/exp030"))
import analyze030 as A  # noqa: E402  (其内 sys.path 指向 fprint；只读 import)
C = A.C

OUT = Path(_os.path.join(_TA_CACHE, "apow")).expanduser()
EXP = Path(_os.path.join(_TA_CACHE, "exp030")).expanduser()
GRID = [0.0, 0.01, 0.02, 0.03, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0]
B = 300


class CellSim:
    """一格：B0 内容、TRUE/SHORT 植入内容、查表。"""

    def __init__(self, key, items, meta, D, floor):
        self.key = key
        uids = A.common_uids(items, meta, D, key)
        self.cell = cell = A.prep(C.Cell([items[u] for u in uids], meta[key]["strategies"]))
        self.I = I = len(uids)
        assert all(len(p) == 3 for p in cell.pres), "假定每题 3 次呈现"
        self.K = np.array([len(it["options"]) for it in cell.items])
        self.base = int(self.K.max())
        fl = floor[key]
        self.dn, self.dB, self.sc = fl["noise_delta_extra"], fl["noise_delta_b0"], fl["shortcut"]

        def cont(ans):
            c = cell.to_content(ans)
            return np.array([[-1 if x is None else x for x in r] for r in c])
        self.b0c = cont(A.rows(items, meta, D["B0"], key, uids))
        assert (self.b0c >= 0).all()
        self.obs = {}  # 实测每个条件的内容
        self.D, self.items, self.meta, self.uids = D, items, meta, uids
        plant = {"TRUE": [A.follow(cell, C.TRUE, i) for i in range(I)],
                 "SHORT": [A.follow(cell, self.sc, i) if self.sc else None for i in range(I)]}
        self.pl = {}
        for t, v in plant.items():
            ok = np.array([a is not None for a in v])
            arr = np.zeros((I, 3), int)
            for i, a in enumerate(v):
                if a is not None:
                    arr[i] = [cell.pres[i][p][1][a[p]] for p in range(3)]
            self.pl[t] = (ok, arr)
        # 查表：内容三元组编码 → T,S,X
        b = self.base
        self.tab = np.full((3, I, b ** 3), np.nan)
        for i in range(I):
            for code in itertools.product(*[range(self.K[i])] * 3):
                T, S, X = self._comp(i, code)
                k = (code[0] * b + code[1]) * b + code[2]
                self.tab[0, i, k], self.tab[1, i, k], self.tab[2, i, k] = T, S, X
        self.TB, self.SB, self.XB = self.comp(self.b0c)

    def _comp(self, i, row):
        c = self.cell
        t = any(all(pl[p] == x for p, x in enumerate(row)) for pl in c.tp[i])
        s = (not t) and any(all(pl[p] == x for p, x in enumerate(row)) for pl in c.sp[i])
        x = (not t) and (not s) and len(set(row)) > 1
        return float(t), float(s), float(x)

    def comp(self, cont):
        """cont (n,3) 内容 → T,S,X 各 (n,)；n 须是 I 的倍数（逐份平铺）。"""
        n = len(cont)
        idx = np.tile(np.arange(self.I), n // self.I)
        b = self.base
        k = (cont[:, 0] * b + cont[:, 1]) * b + cont[:, 2]
        return self.tab[0, idx, k], self.tab[1, idx, k], self.tab[2, idx, k]

    def noise(self, cont, d, rng, Kt):
        m = rng.random(cont.shape) < d
        r = (rng.random(cont.shape) * Kt[:, None]).astype(int)
        return np.where(m, r, cont)

    def shared(self, tgt, N, rng):
        """一次重复里各种子共享的部分（与 floor() 一致）：每题一个均匀数 u（u<f 即被植入，种子间嵌套）、植入行叠 B0 水平噪声的一次实现。"""
        Kt = np.tile(self.K, N)
        ok, arr = self.pl[tgt]
        return dict(u=rng.random(N * self.I), ok=np.tile(ok, N), pl=self.noise(np.tile(arr, (N, 1)), self.dB, rng, Kt), Kt=Kt, N=N)

    def copy(self, f, sh, rng):
        """一个「种子副本」：u<f 的题换成植入内容，再叠该副本自己的噪声 dn → 内容 (N*I,3)。"""
        base = np.tile(self.b0c, (sh["N"], 1))
        if f > 0:
            sel = (sh["u"] < f) & sh["ok"]
            base = np.where(sel[:, None], sh["pl"], base)
        return self.noise(base, self.dn, rng, sh["Kt"])


def verdict_of(cs, TBs, rng, comp):
    """cs：副本内容列表（种子）；TBs：对照 (T,S,X) 已聚合。→ (label, dT, dS)。"""
    vs = [comp(c) for c in cs]
    A3 = [np.mean([v[k] for v in vs], 0) for k in range(3)]
    ds = [A.delta(A3[k], TBs[k], B, rng) for k in range(3)]
    return A.verdict(*ds), ds[0][0], ds[1][0], ds[0][1], ds[1][1]


def power_curve(cs: CellSim, tgt, N, nseed, reps, rng, tau=0.0, grid=GRID):
    """→ {f: dict(power, dT, dS)}；种子 s 的有效 f_s = clip(f + tau·z)。"""
    want = "向TRUE靠拢" if tgt == "TRUE" else "向表内捷径靠拢"
    res = {}
    TBt = tuple(np.tile(x, N) for x in (cs.TB, cs.SB, cs.XB))
    for f in grid:
        h, h2, dT, dS = 0, 0, 0.0, 0.0
        for _ in range(reps):
            fs = [min(1, max(0, f + tau * rng.standard_normal())) if f > 0 else 0 for _ in range(nseed)]
            sh = cs.shared(tgt, N, rng)
            lab, a, b_, loT, loS = verdict_of([cs.copy(x, sh, rng) for x in fs], TBt, rng, cs.comp)
            h += lab == want; dT += a; dS += b_
            h2 += (loT if tgt == 'TRUE' else loS) > 0   # 松口径：目标分量 Δ 的 95% 下界 >0（不要求 ≥MIN_EFF、不管另一方向）
        res[f] = dict(power=h / reps, power_loose=h2 / reps, dT=dT / reps, dS=dS / reps)
    return res


def fstar(pc, key="power"):
    ok = [f for f in pc if f > 0 and pc[f][key] >= A.POWER]
    return (min(ok) if ok else None), pc[0.0][key]


def dstar(pc, tgt, key="power"):
    """f* 对应的平均 Δ（T 或 S 分量）= 80% 检出所需的效应大小。"""
    fs, _ = fstar(pc, key)
    return None if fs is None else round(pc[fs]["dT" if tgt == "TRUE" else "dS"], 3)


def load_cells():
    names = ["B0"] + A.SEEDS["M"] + A.SEEDS["C0"] + A.SEEDS["C1"]
    items, meta, D = A.load(EXP / "out", names)
    floor = json.load(open(EXP / "res" / "floor.json"))
    return items, meta, D, floor


_G = {}


def _init():
    _G["x"] = load_cells()


def build(key):
    items, meta, D, floor = _G["x"]
    return CellSim(key, items, meta, D, floor)


def job(args):
    what, key, reps, kw = args
    cs = build(key)
    rng = np.random.default_rng([20261210, abs(hash(key)) % 10**6 if False else sum(map(ord, key)), sum(map(ord, what))])
    return key, WHAT[what](cs, reps, rng, **kw)


def w_scale(cs, reps, rng, Ns=(1, 2, 4, 8, 16, 32, 64)):
    out = {}
    for N in Ns:
        out[N] = {}
        for tgt in ("TRUE", "SHORT"):
            pc = power_curve(cs, tgt, N, 3, reps, rng)
            fs, fa = fstar(pc)
            fl, fal = fstar(pc, "power_loose")
            out[N][tgt] = dict(fstar=fs, fa=fa, dstar=dstar(pc, tgt), fstar_loose=fl, fa_loose=fal, dstar_loose=dstar(pc, tgt, "power_loose"), curve=pc)
        print(cs.key, N, {t: (out[N][t]["fstar"], out[N][t]["fstar_loose"]) for t in out[N]}, flush=True)
    return out


def seed_tau(cs):
    """从 M 三个种子估种子间离散：每种子 ΔT、ΔS（相对 B0）的 SD（ddof=1）。→ (sdT, sdS)"""
    items, meta, D, _ = _G["x"]
    per = []
    for n in A.SEEDS["M"]:
        c = np.array([[x for x in r] for r in cs.cell.to_content(A.rows(items, meta, D[n], cs.key, cs.uids))])
        T, S, X = cs.comp(c)
        per.append((np.mean(T - cs.TB), np.mean(S - cs.SB)))
    per = np.array(per)
    return per.std(0, ddof=1)


def w_seeds(cs, reps, rng, combos=((1, 3), (1, 6), (1, 10), (2, 3), (4, 3), (4, 6), (4, 10), (16, 3), (16, 6), (16, 10))):
    sdT, sdS = seed_tau(cs)
    out = dict(seed_sd=dict(T=float(sdT), S=float(sdS)))
    for N, ns in combos:
        for tgt in ("TRUE", "SHORT"):
            # 种子间离散换算成 f 的 SD：Δ ≈ f·h，h 取 f=0.5 的模拟斜率（见 scale），这里直接用 Δ 空间 SD / 斜率；斜率在下面估
            slope = _slope(cs, tgt, rng)
            tau = float((sdT if tgt == "TRUE" else sdS) / max(slope, 1e-6))
            for het_on, het in ((False, 0.0), (True, tau)):
                pc = power_curve(cs, tgt, N, ns, reps, rng, tau=het)
                fs, fa = fstar(pc)
                fl, fal = fstar(pc, "power_loose")
                out[f"N{N}_s{ns}_{tgt}_{'het' if het_on else 'nohet'}"] = dict(fstar=fs, fa=fa, fstar_loose=fl, fa_loose=fal, dstar=dstar(pc, tgt), dstar_loose=dstar(pc, tgt, "power_loose"), tau_f=het, slope=slope)
        print(cs.key, N, ns, flush=True)
    return out


_SL = {}


def _slope(cs, tgt, rng):
    """f=0.5 时 E[Δ分量]/0.5：每单位植入比例换来的分量增量（无噪声部分）。"""
    k = (cs.key, tgt)
    if k not in _SL:
        ok, arr = cs.pl[tgt]
        c = np.where(ok[:, None], arr, cs.b0c)
        T, S, _ = cs.comp(c)
        # 全植入的 Δ（无噪声上限）= headroom 内可抬高量；斜率 = 全植入 Δ
        _SL[k] = float(np.mean((T - cs.TB) if tgt == "TRUE" else (S - cs.SB)))
    return _SL[k]


WHAT = dict(scale=w_scale, seeds=w_seeds)


def w_check(cs, reps, rng):
    pc = {t: power_curve(cs, t, 1, 3, reps, rng, grid=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0]) for t in ("TRUE", "SHORT")}
    return {t: dict(fstar=fstar(pc[t])[0], fa=pc[t][0.0]["power"]) for t in pc}


WHAT["check"] = w_check

def calib_f(cs, tgt, dobs, rng):
    """把实测分量 Δ（相对 B0）换算成等效植入比例 f：N=4 下各 f 的平均 Δ（含噪声）线性反插；Δ≤0 → 0。"""
    if dobs <= 0:
        return 0.0
    fs = [0.0, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0]
    TBt = tuple(np.tile(x, 4) for x in (cs.TB, cs.SB, cs.XB))
    d = []
    for f in fs:
        v = []
        for _ in range(20):
            sh = cs.shared(tgt, 4, rng)
            T, S, X = cs.comp(cs.copy(f, sh, rng))
            v.append(np.mean((T - TBt[0]) if tgt == "TRUE" else (S - TBt[1])))
        d.append(np.mean(v))
    return float(np.interp(dobs, np.maximum.accumulate(d), fs))


def w_spec(cs, reps, rng, Ns=(1, 4, 16)):
    """M−C0 的特异性：M（3 种子）对 C0（2 种子，各自在不同题上植入）的判定。
    情景 A：C0 效应 = 实测 C0−B0 的等效 f；B：C0 无效应（f=0，退化为 M−B0 的噪声对照）；C：C0 与 M 同效应（M 无特异成分 → 看误报）。"""
    P = json.load(open(EXP / "res" / "primary.json"))[cs.key]
    c0 = P["C0_vs_B0"]
    out = {}
    for tgt in ("TRUE", "SHORT"):
        dobs = c0["dT"][0] if tgt == "TRUE" else c0["dS"][0]
        fc = calib_f(cs, tgt, dobs, rng)
        out[tgt] = dict(c0_obs_delta=dobs, c0_equiv_f=fc, N={})
        want = "向TRUE靠拢" if tgt == "TRUE" else "向表内捷径靠拢"
        for N in Ns:
            TBt = None
            res = {}
            for scen in ("A", "B", "C"):
                curve = {}
                for f in GRID:
                    h = h2 = 0
                    for _ in range(reps):
                        fb = {"A": fc, "B": 0.0, "C": f}[scen]
                        shM, shC = cs.shared(tgt, N, rng), cs.shared(tgt, N, rng)
                        vM = [cs.comp(cs.copy(f, shM, rng)) for _ in range(3)]
                        vC = [cs.comp(cs.copy(fb, shC, rng)) for _ in range(2)]
                        Am = [np.mean([v[k] for v in vM], 0) for k in range(3)]
                        Bm = [np.mean([v[k] for v in vC], 0) for k in range(3)]
                        ds = [A.delta(Am[k], Bm[k], B, rng) for k in range(3)]
                        h += A.verdict(*ds) == want
                        h2 += ds[0 if tgt == "TRUE" else 1][1] > 0
                    curve[f] = dict(power=h / reps, power_loose=h2 / reps)
                res[scen] = dict(fstar=fstar(curve)[0], fstar_loose=fstar(curve, "power_loose")[0],
                                 power_at_f=curve, false_alarm_at_f1=curve[1.0]["power"] if scen == "C" else None)
            out[tgt]["N"][N] = res
        print(cs.key, tgt, "C0等效f", round(fc, 2), {N: {s: (r["fstar"], r["fstar_loose"]) for s, r in out[tgt]["N"][N].items()} for N in Ns}, flush=True)
    return out


WHAT["spec"] = w_spec

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--what", required=True)
    ap.add_argument("--reps", type=int, default=100)
    ap.add_argument("--cells", default=None)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    keys = a.cells.split(",") if a.cells else A.CELLS
    with Pool(min(9, len(keys)), initializer=_init) as p:
        R = dict(p.map(job, [(a.what, k, a.reps, {}) for k in keys]))
    json.dump(R, open(OUT / f"{a.what}.json", "w"), ensure_ascii=False, indent=1)
    if a.what == "check":
        F = json.load(open(EXP / "res" / "floor.json"))
        for k, v in R.items():
            print(k, "apow", {t: v[t]["fstar"] for t in v}, "floor.json", F[k]["floor"])
