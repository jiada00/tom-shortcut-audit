"""exp019 · 跑固定对抗族（不含 LR，LR 见 lr.py）。

用法：python run_rules.py <split> [--md out.md]
读 out/<split>.jsonl 与 out/<split>.cert.json，只用核证通过的对。
成对分 = pA × pB（平票均分的期望）。b = 该格 F0 三条里成对分最高者。
击穿 = acc − b ≥ .20 且 单侧二项 p(X ≥ round(Σ成对分) | n, b) < .05 / M（M 见 readme 预登记）。
输出 out/<split>.rules.json：{rule: {cell: dict(n, acc, item_acc, crash, p, broke)}}
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from rules import FAMILIES, GATED, RECURSIVE, score_item

HERE = Path(__file__).resolve().parent
M_TESTS = 600          # 预登记冻结（readme §四）；= 进闸门规则数 × 6 格 × 2 集合的上界
ALPHA = .05


def binom_sf(k, n, p):
    if k <= 0:
        return 1.0
    p = min(max(p, 1e-9), 1 - 1e-9)
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def load(split):
    rows = [json.loads(l) for l in open(HERE / "out" / f"{split}.jsonl")]
    cert = json.load(open(HERE / "out" / f"{split}.cert.json"))
    ok = {c["pair_id"] for c in cert["pairs"] if c["ok"]}
    return [r for r in rows if r["pair_id"] in ok]


def main():
    split = sys.argv[1]
    pairs = load(split)
    cells = sorted({f'{r["qtype"]}{r["k"]}' for r in pairs}, key=lambda c: (c[:-1] != "next", c))
    res = {}
    for fam, rules in FAMILIES.items():
        for name, fn in rules.items():
            res[name] = {"_family": fam}
            for cell in cells:
                ps = [r for r in pairs if f'{r["qtype"]}{r["k"]}' == cell]
                pair_sc, item_sc, crash = [], [], 0
                for r in ps:
                    a, ca = score_item(fn, r["A"])
                    b, cb = score_item(fn, r["B"])
                    crash += ca + cb
                    pair_sc.append(a * b)
                    item_sc += [a, b]
                res[name][cell] = dict(n=len(ps), acc=sum(pair_sc) / len(ps), item_acc=sum(item_sc) / len(item_sc),
                                       crash=crash, succ=round(sum(pair_sc)))
    for cell in cells:
        b = max(res[n][cell]["acc"] for n in FAMILIES["F0"])
        for name in res:
            d = res[name][cell]
            d["b"] = b
            d["p"] = binom_sf(d["succ"], d["n"], b)
            d["broke"] = (res[name]["_family"] in GATED and d["acc"] - b >= .20 and d["p"] < ALPHA / M_TESTS)
    # 闸门只看 k ≥ 3 的格（评审① 5；k = 2 是对照格，照报）；n < 30 的格标检验力不足（评审① 7）
    gate_cells = [c for c in cells if int(c[-1]) >= 3]
    res["_gate"] = dict(cells=gate_cells, broke=[(n, c) for n in res if not n.startswith("_") for c in gate_cells if res[n][c]["broke"]],
                        low_power=[c for c in cells if res["F0-first"][c]["n"] < 30])
    json.dump(res, open(HERE / "out" / f"{split}.rules.json", "w"), ensure_ascii=False, indent=1)
    # 表
    hdr = "| 规则 | 族 | " + " | ".join(cells) + " | 击穿格 |"
    lines = [hdr, "|" + "---|" * (len(cells) + 3)]
    for name, d in res.items():
        if name.startswith("_"):
            continue
        cellsv = []
        for c in cells:
            x = d[c]
            s = f'{x["acc"]:.2f}' + ("**击穿**" if x["broke"] else "") + f' ({x["item_acc"]:.2f})'
            if x["crash"]:
                s += f' 崩{x["crash"]}'
            cellsv.append(s)
        tag = d["_family"] + ("·递归" if name in RECURSIVE else "")
        lines.append(f'| {name} | {tag} | ' + " | ".join(cellsv) + f' | {sum(d[c]["broke"] for c in cells)} |')
    lines.append("")
    lines.append("b（各格最强 F0 成对分）：" + "，".join(f'{c} {res["F0-first"][c]["b"]:.3f}' for c in cells))
    lines.append("n（各格核证通过的对数）：" + "，".join(f'{c} {res["F0-first"][c]["n"]}' for c in cells))
    g = res["_gate"]
    lines.append(f"闸门（k≥3 格，本表各进闸门族；**不含 L 族**，L 见 <dev>-<val>.lr.md，整体闸门以两者合判）：{'不过 ' + str(g['broke']) if g['broke'] else '过'}；检验力不足格（n<30）：{g['low_power'] or '无'}")
    out = "\n".join(lines)
    print(out)
    if "--md" in sys.argv:
        Path(sys.argv[sys.argv.index("--md") + 1]).write_text(out + "\n")


if __name__ == "__main__":
    main()
