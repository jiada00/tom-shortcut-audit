"""exp021 · 策略分类器 v2（预登记 readme §四；参数改动只走修订记录）。

v2 按评审① 改：以「题」为单位的似然、题级相关噪声 ρ、呈现级失手 δ、循环移位三次呈现、表面 / 位置策略、
不再用一致偏离护栏（改由 ρ 噪声模型 + 零模型对照承担）、比例层改为判定自助分布 + 题级一致率。

一格数据 = I 道题，每题 R 次呈现（选项循环移位），每次呈现的作答 = 该呈现里的选项序号（格式错误 None）。
每条策略在每题上给出若干「方案」：方案 = 每次呈现应答的内容（选项在原序中的序号），带权重。
  · 内容策略（独点 / 候选均分）：方案 = (c, c, …, c)，候选均分时每个 c 一份权重 —— 一题之内前后一致；
  · 位置策略（POS·首个 / 第二个 / 末个）：方案 = 各呈现里该位置上的内容；
  · 不适用（None）：方案 = 全部内容均分（一题之内一致的随机）。
似然（题 i，策略 s）：
  L_i = (1−ε)·Σ_方案 w·Π_{作答的呈现 p} [(1−δ)·1(作答 = 方案_p) + δ/K] + ε·N_i(ρ)
  N_i(ρ) = ρ·1(各呈现作答内容相同)/K + (1−ρ)/K^{r_i}       （ε 份的题「不按任何策略」：ρ = 前后一致的乱答）
ε、δ、ρ 在格点上取最大似然。零模型 = ε ≡ 1（只有 ρ）。
"""
from __future__ import annotations

import math

import numpy as np

# ── 预登记常数（readme §四）──
TAU = math.log(20)            # 似然比门限（以题为单位）
EPS_MAX = 0.40                # ε̂ 超过它 → 不拟合；(.30, .40] 标「高噪声」
EPS_FLAG = 0.30
PI_MIN = 0.2                  # 混用：两成分各自权重下限
FMT_MAX = 0.2                 # 格式错误（按呈现计）超过它 → 无法解释·格式
R_PRES = 3                    # 每题呈现次数（循环移位）
EPS_GRID = np.concatenate([np.linspace(0.001, 0.6, 31), np.linspace(0.62, 0.999, 9)])
DELTA_GRID = np.array([0.0, 0.05, 0.1, 0.2, 0.3])
RHO_GRID = np.array([0.0, 0.25, 0.5, 0.75, 1.0])
PI_GRID = np.linspace(0.1, 0.9, 9)
EPS_GRID_MIX = np.concatenate([np.linspace(0.001, 0.4, 14), np.array([0.5, 0.7, 0.9])])
TRUE = "TRUE"
POS = {"POS·选项首个": 0, "F0·选项首个": 0, "POS·第二个": 1, "POS·末个": -1}
SURFACE_PREFIX = ("POS", "SURF", "F0·选项首个")


def is_pos(name):
    return name in POS


def is_surface(name):
    return name.startswith(SURFACE_PREFIX)


def shifts(K):
    return sorted({0, math.ceil(K / 3) % K, math.ceil(2 * K / 3) % K}) if K >= 3 else [0, 1][:K]


def presentations(it):
    """→ [(tag, 原序下标列表)]：第 p 次呈现的第 j 个选项 = 原序第 order[j] 个。"""
    K = len(it["options"])
    return [(f"s{sh}", [(j + sh) % K for j in range(K)]) for sh in shifts(K)]


def expand(items):
    """每道题 → 各次呈现（给 run_model 用）。"""
    out = []
    for it in items:
        for tag, order in presentations(it):
            out.append(dict(it, options=[it["options"][j] for j in order], order=order, base=it["uid"], pres=tag,
                            uid=f'{it["uid"]}#{tag}'))
    return out


def plans(it, s):
    """策略 s 在题 it 上的方案：[(权重, (每次呈现应答的原序下标, …))]。"""
    opts = it["options"]
    K = len(opts)
    pres = presentations(it)
    if is_pos(s):
        q = POS[s] % K
        return [(1.0, tuple(order[q] for _, order in pres))]
    d = it["pred"].get(s)
    if not d:
        return [(1.0 / K, (c,) * len(pres)) for c in range(K)]
    tot = sum(d.values())
    return [(p / tot, (opts.index(o),) * len(pres)) for o, p in d.items() if p > 0]


class Cell:
    """一格：题、策略、作答 → 似然所需的充分统计。"""

    def __init__(self, items, strategies):
        self.items, self.S = items, list(strategies)
        self.K = np.array([len(it["options"]) for it in items], dtype=float)
        self.pres = [presentations(it) for it in items]
        self.R = max(len(p) for p in self.pres)
        self.plans = [[plans(it, s) for s in self.S] for it in items]

    def to_content(self, ans):
        """ans[i][p] = 第 p 次呈现里的选项序号 / None → 原序内容下标 / None。"""
        return [[None if a is None else self.pres[i][p][1][a] for p, a in enumerate(row)] for i, row in enumerate(ans)]

    def stats(self, content):
        """→ H (I, M, R+1)：方案命中数直方图的权重；r (I,)；same (I,)。"""
        I, M = len(self.items), len(self.S)
        H = np.zeros((I, M, self.R + 1))
        r = np.zeros(I)
        same = np.zeros(I)
        for i, row in enumerate(content):
            got = [(p, c) for p, c in enumerate(row) if c is not None]
            r[i] = len(got)
            same[i] = float(len({c for _, c in got}) <= 1)
            for m in range(M):
                for w, pl in self.plans[i][m]:
                    h = sum(pl[p] == c for p, c in got)
                    H[i, m, h] += w
        return H, r, same


def _F(H, r, K, delta):
    """Σ_方案 w·Π_p[(1−δ)1(命中)+δ/K] → (D, I, M)。"""
    R1 = H.shape[2]
    h = np.arange(R1)
    a = (1 - delta)[:, None] + delta[:, None] / K[None]          # (D, I)
    b = delta[:, None] / K[None]
    # a^h · b^(r−h)，h > r 的格权重为 0
    with np.errstate(divide="ignore", invalid="ignore"):
        la = np.log(a)[..., None] * h                              # (D, I, R1)
        lb = np.where(h[None, None] <= r[None, :, None],
                      np.log(np.maximum(b, 1e-300))[..., None] * (r[None, :, None] - h), -np.inf)
        lb = np.where((b[..., None] == 0) & (h[None, None] == r[None, :, None]), 0.0, lb)
    return np.einsum("imh,dih->dim", H, np.exp(la + lb))


def _N(r, same, K):
    """噪声题的作答概率 → (P, I)。"""
    return RHO_GRID[:, None] * same[None] / K[None] + (1 - RHO_GRID)[:, None] * K[None] ** (-r[None])


def fit_single(H, r, same, K):
    """→ LL (M,), 参数 (M, 3) = ε, δ, ρ；零模型 LL0。"""
    F = _F(H, r, K, DELTA_GRID)                                    # (D, I, M)
    N = _N(r, same, K)                                             # (P, I)
    e = EPS_GRID[:, None, None, None, None]
    L = np.log((1 - e) * F[None, :, None] + e * N[None, None, :, :, None] + 1e-300).sum(3)   # (E, D, P, M)
    flat = L.reshape(-1, L.shape[-1])
    g = flat.argmax(0)
    E, D, P = np.unravel_index(g, L.shape[:3])
    LL0 = np.log(N + 1e-300).sum(1).max()
    return flat.max(0), np.stack([EPS_GRID[E], DELTA_GRID[D], RHO_GRID[P]], 1), float(LL0)


def fit_mix(H, r, same, K, cand):
    """两策略在题级混用（每题以 π 用 j，否则 k）→ (LL, j, k, π, ε)。cand = 参与的策略下标。"""
    F = _F(H, r, K, DELTA_GRID)[:, :, cand]                        # (D, I, Mc)
    N = _N(r, same, K)
    J, Kk = np.triu_indices(len(cand), 1)
    best = (-np.inf, None, None, None, None)
    e = EPS_GRID_MIX[:, None, None, None, None]
    for pi in PI_GRID:
        m = pi * F[:, :, J] + (1 - pi) * F[:, :, Kk]                # (D, I, pairs)
        L = np.log((1 - e) * m[None, :, None] + e * N[None, None, :, :, None] + 1e-300).sum(3)  # (E, D, P, pairs)
        g = np.unravel_index(L.argmax(), L.shape)
        if L[g] > best[0]:
            best = (float(L[g]), cand[J[g[3]]], cand[Kk[g[3]]], float(pi), float(EPS_GRID_MIX[g[0]]))
    return best


def cat_of(s):
    return "真推理" if s == TRUE else "捷径"


def classify(cell, ans, with_mix=True):
    """ans[i][p] → dict(verdict, cat, best, eps, delta, rho, lr_null, lr_second, mix, fmt_rate, flags)。"""
    S = cell.S
    flat = [a for row in ans for a in row]
    fmt = sum(a is None for a in flat) / max(1, len(flat))
    content = cell.to_content(ans)
    H, r, same = cell.stats(content)
    keep = r > 0
    H, r, same, K = H[keep], r[keep], same[keep], cell.K[keep]
    res = dict(fmt_rate=round(fmt, 3), n=int(keep.sum()), flags=[])
    if fmt > FMT_MAX or keep.sum() == 0:
        return dict(res, cat="无法解释", verdict="无法解释·格式", best=None)
    LL, PAR, LL0 = fit_single(H, r, same, K)
    order = np.argsort(-LL)
    b, s2 = int(order[0]), int(order[1])
    res.update(best=S[b], eps=float(PAR[b, 0]), delta=float(PAR[b, 1]), rho=float(PAR[b, 2]),
               lr_null=float(LL[b] - LL0), lr_second=float(LL[b] - LL[s2]), second=S[s2],
               ll={s: round(float(x), 3) for s, x in zip(S, LL)})
    if PAR[b, 0] > EPS_FLAG:
        res["flags"].append("高噪声")
    if with_mix:
        cand = [j for j in range(len(S)) if LL[j] - LL0 >= TAU]
        if len(cand) >= 2:
            L, j, k, pi, e = fit_mix(H, r, same, K, np.array(cand))
            npairs = len(cand) * (len(cand) - 1) / 2
            pen = TAU + math.log(npairs) + math.log(len(r))
            res["mix"] = dict(pair=[S[j], S[k]], pi=pi, eps=e, gain=round(L - LL[b], 3), pen=round(pen, 3))
            if PI_MIN <= pi <= 1 - PI_MIN and e <= EPS_MAX and L - LL[b] >= pen:
                sub = "TRUE+捷径" if TRUE in (S[j], S[k]) else "捷径+捷径"
                return dict(res, cat="混用", verdict=f"混用:{S[j]}+{S[k]}", sub=sub)
    if PAR[b, 0] > EPS_MAX or LL[b] - LL0 < TAU:
        return dict(res, cat="无法解释", verdict="无法解释·不拟合")
    if LL[b] - LL[s2] >= TAU:
        return dict(res, cat=cat_of(S[b]), verdict=S[b])
    tied = [S[j] for j in order if LL[b] - LL[j] < TAU]
    if TRUE in tied:
        return dict(res, cat="无法解释", verdict="无法解释·真/捷径不可分:" + "|".join(tied))
    return dict(res, cat="捷径", verdict="捷径(未定):" + "|".join(tied))


def stability(cell, ans, n_boot=200, seed=0):
    """按题整簇自助：判定类别与标签的分布 → (类别分布, 众数标签, 众数占比)。"""
    rng = np.random.default_rng(seed)
    I = len(ans)
    cats, labs = {}, {}
    for _ in range(n_boot):
        idx = rng.integers(0, I, I)
        sub = Cell.__new__(Cell)
        sub.items = [cell.items[i] for i in idx]
        sub.S, sub.K, sub.R = cell.S, cell.K[idx], cell.R
        sub.pres = [cell.pres[i] for i in idx]
        sub.plans = [cell.plans[i] for i in idx]
        v = classify(sub, [ans[i] for i in idx], with_mix=True)
        cats[v["cat"]] = cats.get(v["cat"], 0) + 1
        labs[v["verdict"]] = labs.get(v["verdict"], 0) + 1
    mode = max(labs, key=labs.get)
    return {k: v / n_boot for k, v in cats.items()}, mode, labs[mode] / n_boot


def agreement(cell, ans):
    """题级一致率：每题「各呈现作答都落在该策略的某方案上」。→ {策略: 比例}，另给 真only / 捷径only / 都 / 都不。"""
    content = cell.to_content(ans)
    out = {}
    hit = np.zeros((len(ans), len(cell.S)), bool)
    for i, row in enumerate(content):
        got = [(p, c) for p, c in enumerate(row) if c is not None]
        if not got:
            continue
        for m, s in enumerate(cell.S):
            if cell.plans[i][m] and not (s != TRUE and not cell.items[i]["pred"].get(s) and not is_pos(s)):
                hit[i, m] = any(all(pl[p] == c for p, c in got) for _, pl in cell.plans[i][m])
    for m, s in enumerate(cell.S):
        out[s] = round(float(hit[:, m].mean()), 3)
    ti = cell.S.index(TRUE)
    other = np.delete(hit, ti, 1).any(1)
    t = hit[:, ti]
    out["_真only"] = round(float((t & ~other).mean()), 3)
    out["_捷径only"] = round(float((~t & other).mean()), 3)
    out["_都"] = round(float((t & other).mean()), 3)
    out["_都不"] = round(float((~t & ~other).mean()), 3)
    return out


def simulate(cell, s_idx, eps, rng, rho=1.0, delta=0.1, mix=None, other=None):
    """假答题者（与似然同一生成模型）。other = 自定义作答函数 f(题序, 呈现序, 呈现选项原序下标) → 选项序号（表面空模型用）。"""
    ans = []
    for i, it in enumerate(cell.items):
        K = len(it["options"])
        pres = cell.pres[i]
        if rng.random() < eps:
            if rng.random() < rho:
                c = int(rng.integers(K))
                ans.append([order.index(c) for _, order in pres])
            else:
                ans.append([int(rng.integers(K)) for _ in pres])
            continue
        if other is not None:
            row = [other(i, p, order) for p, (_, order) in enumerate(pres)]
        else:
            j = s_idx
            if mix is not None:
                j = mix[0] if rng.random() < mix[2] else mix[1]
            pl = cell.plans[i][j]
            w = np.array([x for x, _ in pl])
            plan = pl[int(rng.choice(len(pl), p=w / w.sum()))][1]
            row = [order.index(plan[p]) for p, (_, order) in enumerate(pres)]
        row = [int(rng.integers(K)) if rng.random() < delta else a for a in row]
        ans.append(row)
    return ans
