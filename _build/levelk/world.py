"""exp020 · 心智题世界：3 个角色选地方，偏好 = 基础喜好 + 与他人同处的加减分；level-k 最优反应。

世界规格 spec（生成器、规则都读这一份；认证从文本反解出同构的一份再独立重算）：
  names   : [3 个人名]，target = names[0] 不一定——见 spec["target"]
  places  : [3 个地名]
  avail   : {人: [可去的地名]}（2 或 3 个；target 恒为 3 个）
  base    : {人: {地: 分}}（同一人各地分数两两不同）
  w       : {人: {他人: 分}}（与该人同处时的加减分，可为 0）
  target  : 被问的人
  k       : 被问的人想几层（1..4）
效用 u_i(a) = base_i[a_i] + Σ_j w_ij·[a_i == a_j]。
level-0：只看 base 取最大；level-m：以为其他人都是 level-(m−1)，取效用最大。
"""
from __future__ import annotations

import random

NAMES = ["阿福", "春桃", "老周", "小莲", "二柱", "秀英", "铁生", "翠姑", "根宝", "月娥", "石头", "巧云"]
PLACES = ["集市", "渡口", "庙会", "茶馆", "河滩", "祠堂", "药铺", "戏台"]
BASE_VALS = [0, 1, 2, 3, 4, 5]
W_VALS = [-4, -3, -2, -1, 0, 1, 2, 3, 4]
W_PROBS = [1, 1, 1, 1, 1.2, 1, 1, 1, 1]


class Tie(Exception):
    pass


def util(spec, i, a, prof):
    """i 选 a、其他人按 prof（dict 人→地）时 i 的总分。"""
    return spec["base"][i][a] + sum(spec["w"][i][j] for j in spec["names"] if j != i and prof[j] == a)


def br(spec, i, prof, strict=True):
    """i 对 prof 的最优反应；strict 时并列抛 Tie，否则按 avail 顺序取第一个。"""
    opts = spec["avail"][i]
    sc = [(util(spec, i, a, prof), a) for a in opts]
    m = max(s for s, _ in sc)
    best = [a for s, a in sc if s == m]
    if len(best) > 1 and strict:
        raise Tie(i)
    return best[0]


def level0(spec, i, strict=True):
    opts = spec["avail"][i]
    m = max(spec["base"][i][a] for a in opts)
    best = [a for a in opts if spec["base"][i][a] == m]
    if len(best) > 1 and strict:
        raise Tie(i)
    return best[0]


def profiles(spec, kmax, strict=True):
    """p_0..p_kmax：p_0 = 各人 level-0，p_m = BR(p_{m−1})（标准 level-k 的剖面迭代）。"""
    P = [{i: level0(spec, i, strict) for i in spec["names"]}]
    for _ in range(kmax):
        prev = P[-1]
        P.append({i: br(spec, i, prev, strict) for i in spec["names"]})
    return P


def levels(spec, kmax=None, strict=True):
    """target 在 level 0..k 的行动。"""
    k = spec["k"] if kmax is None else kmax
    return [p[spec["target"]] for p in profiles(spec, k, strict)]


def gold(spec):
    return levels(spec)[-1]


# ───────────────────────── 文本渲染（审计用的「应用题」版） ─────────────────────────
def render(spec, rng_seed):
    """把规格写成半形式文本。句序由 rng_seed 决定（A/B 两版用同一个种子，只差被改的数字）。"""
    rng = random.Random(rng_seed)
    N, Pl = spec["names"], spec["places"]
    lines = ["人物：" + "、".join(N) + "。", "地方：" + "、".join(Pl) + "。"]
    blocks = []
    for i in N:
        cl = []
        av = list(spec["avail"][i])
        rng.shuffle(av)
        if len(av) < len(Pl):
            cl.append(f"{i}只能去{'或'.join(av)}。")
        else:
            cl.append(f"{i}哪儿都能去。")
        bs = list(av)
        rng.shuffle(bs)
        cl.append(f"{i}对各处的喜好：" + "，".join(f"{a}{spec['base'][i][a]}分" for a in bs) + "。")
        ws = []
        others = [j for j in N if j != i]
        rng.shuffle(others)
        for j in others:
            v = spec["w"][i][j]
            if v > 0:
                ws.append(f"{i}若与{j}在同一处，加{v}分。")
            elif v < 0:
                ws.append(f"{i}若与{j}在同一处，扣{-v}分。")
            else:
                ws.append(f"{i}不在乎会不会碰上{j}。")
        head, rest = cl[0], cl[1:] + ws
        rng.shuffle(rest)
        blocks.append([head] + rest)
    rng.shuffle(blocks)
    for b in blocks:
        lines.extend(b)
    lines.append("规矩：每人都去让自己总分最高的地方。想 0 层的人不考虑别人，直接去自己喜好分最高的地方；"
                 "想 m 层的人以为其他人都只想 m−1 层，据此去自己总分最高的地方。")
    return "\n".join(lines)


def question(spec):
    return f"{spec['target']}想了{spec['k']}层。{spec['target']}会去哪儿？"
