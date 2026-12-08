"""exp019 · 独立核证器。不 import gen / sem / tpl：只读题面文字，自己解析、自己算。

算法与生成器刻意不同：生成器是前向模拟；这里是**倒推 + 记忆化**——
  val(path, d)：第 d 日之前 path 的值 = 第 d 日之前最后一件「对 path 生效的写入」给的值；
  mole(h, d)：第 d 日之前 h 认定的内鬼 = 最后一句「h 没把说话人当内鬼」的指认给的名字。
逐对核：①A/B 文本只差一行且该行两名对调；②金答案重算一致且 A≠B；③有效阶数（倒推链长）= k；
④每层承重（删去该层那一句，答案变）；⑤next 题的低阶看法都 ≠ 金；why 题恰一个选项为真。
用法：python cert.py out/<split>.jsonl  → 打印对账表，写 out/<split>.cert.json（逐对结论）
"""
from __future__ import annotations

import json
import re
import sys
from functools import lru_cache
from pathlib import Path

INIT, NOBODY = "<INIT>", "<NOBODY>"


# ───────────── 解析 ─────────────
def parse(story: str, question: str):
    lines = story.split("\n")
    cast = next(l for l in lines if l.startswith("人物："))[3:].rstrip("。").split("、")
    N = "(" + "|".join(map(re.escape, sorted(cast, key=len, reverse=True))) + ")"
    pol_line = next(l for l in lines if l.startswith("各人的打算："))[6:].rstrip("。")
    target = {}
    for part in pol_line.split("；"):
        m = re.fullmatch(N + "一心要堵" + N, part)
        if m:
            target[m.group(1)] = m.group(2)
            continue
        m = re.fullmatch(N + "要去碰头", part)
        if not m:
            raise ValueError("policy? " + part)
        target[m.group(1)] = None
    P = r"([^，。：、]+?)"
    pats = [
        ("tell", N + "悄悄告诉" + N + "：碰头改在" + P, ("s", "h", "v")),
        ("tell", N + "从" + N + "那里私下听说，碰头改在了" + P, ("h", "s", "v")),
        ("tell", N + "找到" + N + "，私下说碰头定在" + P, ("s", "h", "v")),
        ("see", N + "暗中看见" + N + "动身去碰头，" + N + "没察觉", ("o", "a", "a2")),
        ("see", N + "动身去碰头，躲在一旁的" + N + "都看在眼里", ("a", "o")),
        ("see", N + "躲在暗处，瞧见" + N + "出门赴约，" + N + "并不知情", ("o", "a", "a2")),
        ("see", N + "暗中看见" + N + "动身去堵" + N + "，" + N + "没察觉", ("o", "a", "t", "a2")),
        ("see", N + "动身去找" + N + "，躲在一旁的" + N + "都看在眼里", ("a", "t", "o")),
        ("see", N + "躲在暗处，瞧见" + N + "出门去寻" + N + "，" + N + "并不知情", ("o", "a", "t", "a2")),
        ("acc", N + "私下对" + N + "说：" + N + "是内鬼", ("s", "h", "z")),
        ("acc", N + "听" + N + "私下讲，" + N + "才是内鬼", ("h", "s", "z")),
        ("acc", N + "拉住" + N + "，悄声说" + N + "是内鬼", ("s", "h", "z")),
    ]
    events = {}
    for l in lines:
        m = re.fullmatch(r"(?:回头说)?第(\d+)日，(.+)。", l)
        if not m:
            continue
        d, body = int(m.group(1)), m.group(2)
        hit = None
        for kind, pat, keys in pats:
            mm = re.fullmatch(pat, body)
            if mm:
                hit = (kind, dict(zip(keys, mm.groups())))
                break
        if hit is None:
            raise ValueError("event? " + body)
        kind, f = hit
        if kind == "see":
            if "a2" in f and f["a2"] != f["a"]:
                raise ValueError("see mismatch " + body)
            if target.get(f["a"]) != f.get("t"):
                raise ValueError("see/policy mismatch " + body)
        if d in events:
            raise ValueError(f"dup day {d}")
        events[d] = (kind, f)
    days = sorted(events)
    if days != list(range(1, len(days) + 1)):
        raise ValueError("day gap")
    q = None
    m = re.fullmatch(r"第(\d+)日之后，" + N + "动身去堵" + N + "。照他那时的看法，他会往哪儿去？", question)
    if m:
        q = ("next", m.group(2), m.group(3))
    m = re.fullmatch(r"第(\d+)日之后，" + N + "动身去了" + P + r"——他确实是冲那儿去的，不是做样子。他为什么去\3？", question)
    if m:
        q = ("why", m.group(2), m.group(3))
    if q is None:
        raise ValueError("question?")
    return cast, target, [events[d] for d in days], q


def policy_path(target, p):
    out = [p]
    while target.get(out[-1]) is not None:
        out.append(target[out[-1]])
        if len(out) > len(target) + 1:
            raise ValueError("cycle")
    return tuple(out)


# ───────────── 倒推求值 ─────────────
class World:
    def __init__(self, target, events, drop=None):
        self.t = target
        self.ev = events                    # 下标 i = 第 i+1 日
        self.drop = drop
        self.val = lru_cache(maxsize=None)(self._val)
        self.mole = lru_cache(maxsize=None)(self._mole)

    def _mole(self, h, upto):
        for i in range(upto - 1, -1, -1):
            if i == self.drop:
                continue
            kind, f = self.ev[i]
            if kind == "acc" and f["h"] == h and self.mole(h, i) != f["s"]:
                return f["z"]
        return NOBODY

    def writer(self, path, upto):
        """第 upto 件之前对 path 最后一次生效的写入：(下标, 值) 或 None。"""
        for i in range(upto - 1, -1, -1):
            if i == self.drop:
                continue
            kind, f = self.ev[i]
            if len(path) == 1 and kind == "tell" and f["h"] == path[0]:
                if self.mole(f["h"], i) != f["s"]:
                    return i, f["v"]
            elif len(path) > 1 and kind == "see" and f["o"] == path[0] and f["a"] == path[1]:
                if policy_path(self.t, f["a"]) != path[1:]:
                    continue
                if self.mole(f["o"], i) == f["a"]:
                    continue
                v = self.val(path[1:], i)
                if v != INIT:
                    return i, v
        return None

    def _val(self, path, upto):
        w = self.writer(path, upto)
        return INIT if w is None else w[1]

    def chain(self, path):
        """倒推链：顶层写入 → 被看者打算路径在那一刻的写入 → … → 告诉。返回下标列表。"""
        out, upto = [], len(self.ev)
        while True:
            w = self.writer(path, upto)
            if w is None:
                return out + [None]
            i = w[0]
            out.append(i)
            if len(path) == 1:
                return out
            path, upto = path[1:], i

    def illegal(self):
        """被看者此刻毫无打算的 see（规则上不许出现）。"""
        bad = []
        for i, (kind, f) in enumerate(self.ev):
            if kind == "see" and i != self.drop:
                if self.val(policy_path(self.t, f["a"]), i) == INIT:
                    bad.append(i)
        return bad


WHY_OPT = re.compile(r"他要堵([^：]+)：他以为(.+)以为碰头在(.+)")


def option_path(X, opt, target):
    if opt.startswith("他自己以为碰头在"):
        return (X,), opt[len("他自己以为碰头在"):]
    m = WHY_OPT.fullmatch(opt)
    names = tuple(m.group(2).split("以为"))
    if names[0] != m.group(1):
        raise ValueError("opt head")
    return (X,) + names, m.group(3)


def certify_one(it):
    """返回 dict(gold, eff_order, layers_ok, lower_ok, unique_ok, chain)。"""
    cast, target, events, q = parse(it["story"], it["question"])
    W = World(target, events)
    res = dict(illegal=W.illegal())
    n = len(events)
    if q[0] == "next":
        X, c2 = q[1], q[2]
        path = (X,) + policy_path(target, c2)
        g = W.val(path, n)
        res["gold"] = g
        res["k"] = len(path)
        lows = [W.val((X,), n), W.val(path[1:], n)]
        if len(path) >= 3:
            lows.append(W.val((X,) + path[2:], n))
        res["lower_ok"] = g not in lows
        res["unique_ok"] = it["options"].count(g) == 1
    else:
        X, Pl = q[1], q[2]
        truth = []
        for o in it["options"]:
            op, v = option_path(X, o, target)
            if v != Pl:
                raise ValueError("opt place")
            if op[1:] and op[1:] != policy_path(target, op[1]):
                truth.append(False)          # 链与公开打算对不上：必假
                continue
            truth.append(W.val(op, n) == Pl)
        res["unique_ok"] = sum(truth) == 1
        res["lower_ok"] = True
        if sum(truth) != 1:
            res["gold"] = None
            return res
        res["gold"] = it["options"][truth.index(True)]
        path, _ = option_path(X, res["gold"], target)
        g = Pl
        res["k"] = len(path)
    ch = W.chain(path)
    res["chain"] = ch
    res["eff_order"] = None if None in ch else len(ch)
    if None in ch:
        res["layers_ok"] = False
        return res
    ok = []
    for i in ch:
        Wd = World(target, events, drop=i)
        ok.append(Wd.val(path, n) != g)
    res["layers_ok"] = all(ok)
    res["layers"] = ok
    return res


def diff_line(a, b):
    la, lb = a.split("\n"), b.split("\n")
    if len(la) != len(lb):
        return None
    d = [(x, y) for x, y in zip(la, lb) if x != y]
    return d[0] if len(d) == 1 else None


def certify_pair(r):
    out = dict(pair_id=r["pair_id"], cell=f'{r["qtype"]}{r["k"]}')
    try:
        A, B = certify_one(r["A"]), certify_one(r["B"])
    except Exception as e:  # noqa: BLE001
        out.update(ok=False, why=f"parse: {e}")
        return out
    d = diff_line(r["A"]["story"], r["B"]["story"])
    swap_ok = d is not None and sorted(d[0]) == sorted(d[1]) and "内鬼" in d[0]
    k = r["k"]
    checks = dict(
        swap=swap_ok,
        legal=not A["illegal"] and not B["illegal"],
        goldA=A["gold"] == r["A"]["gold"], goldB=B["gold"] == r["B"]["gold"],
        differ=A["gold"] != B["gold"],
        orderA=A.get("eff_order") == k == A.get("k"), orderB=B.get("eff_order") == k == B.get("k"),
        layersA=A.get("layers_ok", False), layersB=B.get("layers_ok", False),
        lowerA=A["lower_ok"], lowerB=B["lower_ok"], uniqA=A["unique_ok"], uniqB=B["unique_ok"],
    )
    # 与生成器逐项对账：倒推链（下标）要一致
    m = r["meta"]
    checks["traceA"] = A.get("chain") == m["traceA"]
    checks["traceB"] = B.get("chain") == m["traceB"]
    out["checks"] = checks
    out["ok"] = all(checks.values())
    out["why"] = ",".join(c for c, v in checks.items() if not v)
    return out


def main():
    p = Path(sys.argv[1])
    rows = [json.loads(l) for l in open(p)]
    res, tally = [], {}
    for r in rows:
        cell = f'{r["qtype"]}{r["k"]}'
        t = tally.setdefault(cell, dict(gen_failed=0, pairs=0, cert_ok=0, mismatch=0, reasons={}))
        if r.get("failed"):
            t["gen_failed"] += 1
            continue
        t["pairs"] += 1
        c = certify_pair(r)
        res.append(c)
        if c["ok"]:
            t["cert_ok"] += 1
        else:
            t["mismatch"] += 1
            t["reasons"][c["why"]] = t["reasons"].get(c["why"], 0) + 1
    outp = p.with_suffix(".cert.json")
    json.dump(dict(tally=tally, pairs=res), open(outp, "w"), ensure_ascii=False, indent=1)
    for cell, t in tally.items():
        print(cell, {x: y for x, y in t.items()})
    print("wrote", outp)


if __name__ == "__main__":
    main()
