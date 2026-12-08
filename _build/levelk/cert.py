"""exp020 独立认证：只读文本（text + question + options），自己反解规格，用递归信念树重算 level-k。
不 import world.py / gen.py。不一致的题作废并计数。

用法：python3 cert.py out/dev.jsonl
"""
from __future__ import annotations

import json
import re
import sys
from functools import lru_cache


def parse(text, question):
    L = text.split("\n")
    names = L[0][len("人物："):].rstrip("。").split("、")
    places = L[1][len("地方："):].rstrip("。").split("、")
    avail, base, w = {}, {n: {} for n in names}, {n: {} for n in names}
    nm = "|".join(map(re.escape, names))
    pl = "|".join(map(re.escape, places))
    for s in L[2:]:
        if s.startswith("规矩："):
            continue
        if m := re.fullmatch(rf"({nm})哪儿都能去。", s):
            avail[m[1]] = list(places)
        elif m := re.fullmatch(rf"({nm})只能去((?:{pl})(?:或(?:{pl}))*)。", s):
            avail[m[1]] = m[2].split("或")
        elif m := re.fullmatch(rf"({nm})对各处的喜好：(.*)。", s):
            for kv in m[2].split("，"):
                mm = re.fullmatch(rf"({pl})(\d+)分", kv)
                base[m[1]][mm[1]] = int(mm[2])
        elif m := re.fullmatch(rf"({nm})若与({nm})在同一处，(加|扣)(\d+)分。", s):
            w[m[1]][m[2]] = int(m[4]) * (1 if m[3] == "加" else -1)
        elif m := re.fullmatch(rf"({nm})不在乎会不会碰上({nm})。", s):
            w[m[1]][m[2]] = 0
        else:
            raise ValueError(f"无法解析：{s}")
    m = re.fullmatch(rf"({nm})想了(\d+)层。\1会去哪儿？", question)
    t, k = m[1], int(m[2])
    for n in names:
        assert set(avail[n]) == set(base[n]), n
        assert set(w[n]) == set(names) - {n}, n
    return dict(names=names, avail=avail, base=base, w=w, target=t, k=k)


def solve(S):
    """递归信念树：act(i, m) = i 想 m 层时的行动；他以为每个他人 j 想 m−1 层，即 act(j, m−1)。
    返回 (答案, 是否全程无并列)。"""
    names, avail, base, w = S["names"], S["avail"], S["base"], S["w"]
    ok = [True]

    @lru_cache(None)
    def act(i, m):
        if m == 0:
            sc = {a: base[i][a] for a in avail[i]}
        else:
            others = {j: act(j, m - 1) for j in names if j != i}
            sc = {a: base[i][a] + sum(w[i][j] for j, b in others.items() if b == a) for a in avail[i]}
        top = max(sc.values())
        best = [a for a in avail[i] if sc[a] == top]
        if len(best) != 1:
            ok[0] = False
        return best[0]

    ans = act(S["target"], S["k"])
    # 并列检查覆盖整棵树：把 0..k 层所有人都算一遍
    for m in range(S["k"] + 1):
        for n in names:
            act(n, m)
    return ans, ok[0], [act(S["target"], m) for m in range(S["k"] + 1)]


def certify(rec):
    bad = []
    for tag in ("A", "B"):
        X = rec[tag]
        S = parse(X["text"], X["question"])
        ans, clean, lv = solve(S)
        R = X.get("spec")
        if R is not None:   # 评审① F9.5：规则读的 spec 必须与文本反解一致
            same = (R["names"] == S["names"] and R["target"] == S["target"] and R["k"] == S["k"]
                    and all(set(R["avail"][n]) == set(S["avail"][n]) for n in S["names"])
                    and R["base"] == S["base"] and R["w"] == S["w"])
            if not same:
                bad.append(f"{tag}:规格与文本不符")
        if not clean:
            bad.append(f"{tag}:并列")
        if ans != X["gold"]:
            bad.append(f"{tag}:金标不符 {ans}≠{X['gold']}")
        if ans not in X["options"]:
            bad.append(f"{tag}:不在选项")
        if lv[-1] == lv[-2]:
            bad.append(f"{tag}:L_k=L_(k-1)")
        rec[tag]["_cert_levels"] = lv
    k = rec["k"]
    if rec["A"]["_cert_levels"][:k] != rec["B"]["_cert_levels"][:k]:
        bad.append("AB 低层不同")
    if rec["A"]["gold"] == rec["B"]["gold"]:
        bad.append("AB 金标相同")
    return bad


def main(path):
    n = nbad = 0
    for line in open(path):
        rec = json.loads(line)
        n += 1
        b = certify(rec)
        if b:
            nbad += 1
            print(rec["id"], b)
    print(json.dumps({"file": path, "pairs": n, "cert_fail": nbad}, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
