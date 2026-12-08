"""exp006 解析、区间、结论规则（纯函数，无外部依赖）。"""
from __future__ import annotations

import math
import re
import unicodedata

Z = 1.959964
CRIT = Z * Z
THRESH = 0.15


def parse_answer(raw):
    """只接受完整答案：回答整体（去粗体/标点/空白后）是单个 A 或 B，或「答案：A」固定格式。
    「不是A」「A还是B」「A，因为…」等 = 解析失败（None）。返回 0/1/None。"""
    t = unicodedata.normalize("NFKC", raw or "")
    t = re.sub(r"[*_`]", "", t).strip()
    m = re.fullmatch(r"[\s\W_]*([AB])[\s\W_]*", t) or re.fullmatch(r"(?:最终)?答案\s*[:：]\s*([AB])[\s\W_]*", t)
    return "AB".index(m.group(1)) if m else None


def wilson(k, n, z=Z):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def _loglik(q, d, b, c, n):
    r = 0.0
    for cnt, arg in ((b, q + d), (c, q), (n - b - c, 1 - 2 * q - d)):
        if cnt:
            if arg <= 0:
                return -1e300
            r += cnt * math.log(arg)
    return r


def _qtilde(d, b, c, n):
    lo, hi = max(0.0, -d), (1 - d) / 2
    lo, hi = lo + 1e-13, hi - 1e-13
    if hi <= lo:
        return max(lo, 0.0)
    for _ in range(200):
        m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if _loglik(m1, d, b, c, n) < _loglik(m2, d, b, c, n):
            lo = m1
        else:
            hi = m2
    return (lo + hi) / 2


def _z2(d, b, c, n):
    q = _qtilde(d, b, c, n)
    var = n * (2 * q + d - d * d)
    num = (b - c - n * d) ** 2
    return float("inf") if var <= 0 and num > 0 else (0.0 if var <= 0 else num / var)


def tango(b, c, n, crit=CRIT):
    """Tango (1998) 配对差（p10 − p01）的 95% 得分区间。b = (1,0) 对数，c = (0,1) 对数，n = 总对数（含两版都对/都错）。
    b=c=0 时给出非退化区间（上界 = crit/(n+crit)）。返回 (差, 下界, 上界)。"""
    if n <= 0:
        return (float("nan"),) * 3
    d0 = (b - c) / n
    def bound(side):
        lo, hi = (d0, 1 - 1e-9) if side > 0 else (-1 + 1e-9, d0)
        end = hi if side > 0 else lo
        if _z2(end, b, c, n) <= crit:
            return 1.0 if side > 0 else -1.0
        a, z = (d0, end) if side > 0 else (end, d0)
        # 在 [a,z] 上 Z² 从 d0 一侧的 0 单调增到 end 一侧：找穿越 crit 的点
        inside, outside = (a, z) if side > 0 else (z, a)
        for _ in range(100):
            mid = (inside + outside) / 2
            if _z2(mid, b, c, n) <= crit:
                inside = mid
            else:
                outside = mid
        return inside
    return (d0, bound(-1), bound(+1))


def conclude(lo, hi):
    """差值方向：正 = 掉分。"""
    if lo > THRESH:
        return "掉分达到 .15"
    if lo > -THRESH and hi < THRESH:
        return "可排除 .15 以上的差"
    return "证据不足"


def n_star(max_n=200):
    """两版（或两问）全对时，区间完全落在 (−.15, .15) 所需的最小对数。"""
    for n in range(2, max_n):
        _, lo, hi = tango(0, 0, n)
        if lo > -THRESH and hi < THRESH:
            return n
    raise RuntimeError("n* 超过上限")
