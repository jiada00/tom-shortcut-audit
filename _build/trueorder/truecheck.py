"""「真 n 阶」判定（只读题面文本）：见 docs/experiments/exp011-true-order/readme.md 二。
单版本：(1) 有效阶满：前缀 1..n 的最新支持挪动两两不同；(2) 语义稳健：去掉「到走廊一眼看清」或「贴玻璃的人不留意走廊」两种变体下金标不变。
成对：(3) 两版金标不同；(4) 现实与 1..n-1 前缀金标两版相同；(5) STRICT 里每条非递归规则在该对上的期望成对分 ≤ .25（rules.pair_score：24 种选项顺序取均值、弃权按 1/4、两版相乘）。"""
import replay, rules


def version_fail(story, chain):
    n = len(chain)
    r = replay.simulate(story, chain)
    if len(set(r["support"][1:])) != n:
        return "effective_order"
    if r["support"][n] == r["support"][0]:  # 评审 ① 第二轮 DeepSeek P1-3：第 n 层答案不能就是现实（stale support）
        return "stale_support"
    if not rules.robust_ok(story, chain, r["loc"][n]):
        return "robust"
    return None


def pair_fail(sx, sy, chain):
    n = len(chain)
    f = pair_shape(sx, sy, chain)
    if f:
        return f
    rx, ry = replay.simulate(sx, chain), replay.simulate(sy, chain)
    if rx["loc"][n] == ry["loc"][n]:
        return "pair_same_gold"
    if rx["loc"][:n] != ry["loc"][:n]:
        return "pair_prefix_differs"
    f = version_fail(sx, chain) or version_fail(sy, chain)
    if f:
        return f
    for name, fn in rules.strict_rules(n).items():  # 期望成对分（见 rules.pair_score）
        if rules.pair_score(fn, sx, sy, chain, rx["loc"][n], ry["loc"][n]) > rules.STRICT_MAX:
            return "rule:" + name
    return None


def pair_shape(sx, sy, chain):
    """评审 ① 第二轮 DeepSeek P1-2：两版只差一处相邻两句互换（两句是链上不同人的 act）；每次挪动的出处 = 物品当时所在处。"""
    _, _, ex = replay.parse(sx)
    _, _, ey = replay.parse(sy)
    for ev in (ex, ey):
        cur = None
        for e in ev:
            if e["t"] == "move":
                if cur is not None and e.get("src") not in (None, cur):
                    return "src_chain"
                cur = e["dest"]
    if len(ex) != len(ey):
        return "shape_len"
    diff = [i for i, (a, b) in enumerate(zip(ex, ey)) if a["text"] != b["text"]]
    if len(diff) != 2 or diff[1] != diff[0] + 1:
        return "shape_diff"
    i = diff[0]
    if ex[i]["text"] != ey[i + 1]["text"] or ex[i + 1]["text"] != ey[i]["text"]:
        return "shape_swap"
    a, b = ex[i], ex[i + 1]
    if a["t"] != "act" or b["t"] != "act" or a["actor"] == b["actor"] or a["actor"] not in chain or b["actor"] not in chain:
        return "shape_kind"
    if sorted(replay.T[e["tid"]]["visible_to"] for e in (a, b)) != ["all", "corridor"]:
        return "shape_kind"  # 第三轮外审 P2：一句进出门（全员可见）、一句贴/离玻璃（只有走廊可见）
    if sum(e["t"] == "move" and e.get("src") is None for e in ex) != 1:
        return "src_chain"   # 初放只出现一次
    return None
