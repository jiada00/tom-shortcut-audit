"""终审回应（事后，族边界敏感性）：hitom_xcell.py 的族 M = 70 含阶 0（现实题，判据不计）与阶 1（exp016 认定为简化正确算法）。
这里用同一解析逻辑，报三种族边界下关注格的 Holm p：全部 70 / 去阶 0 / 去阶 0–1。不改 hitom_xcell.py。
用法：python3 _build/gapa/a5/hitom_xcell_sens.py docs/experiments/exp016-public-tom-shortcuts/judge_out_cotp.md"""
import re, sys
txt = open(sys.argv[1]).read()
hi = txt.split("## Hi-ToM")[1].split("\n## ")[0]
rows = []
for blk in re.split(r"\n### 格 ", hi)[1:]:
    cell = blk.split("（")[0]
    for m in re.finditer(r"^\| (\S+) \| ([\d.]+) \| ([+-][\d.]+) \| ([\d.e+-]+) \| (\S+) \|$", blk, re.M):
        name, a, gap, p, hit = m.groups()
        if "参照" not in name:
            rows.append((cell, name, float(a), float(gap), float(p)))


def holm(rs):
    M = len(rs); o = sorted(range(M), key=lambda i: rs[i][4]); h, run = [0.0] * M, 0.0
    for r, i in enumerate(o):
        run = max(run, (M - r) * rs[i][4]); h[i] = min(1, run)
    return {(rs[i][0], rs[i][1]): h[i] for i in range(M)}


fams = {"全部": rows, "去阶0": [r for r in rows if not r[0].startswith("(0")],
        "去阶0–1": [r for r in rows if not r[0].startswith(("(0", "(1"))]}
H = {k: holm(v) for k, v in fams.items()}
print("族 | M"); [print(f"{k} | {len(v)}") for k, v in fams.items()]
print("\n格 | 对象 | acc | 差 | p | " + " | ".join(f"Holm·{k}" for k in fams) + " | 三种族边界下都 < .05？")
for c, n, a, g, p in rows:
    if p < .01 and not c.startswith(("(0", "(1")):
        hs = [H[k].get((c, n)) for k in fams]
        print(f"{c} | {n} | {a:.3f} | {g:+.3f} | {p:.2e} | " + " | ".join(f"{h:.3g}" for h in hs) + f" | {'是' if all(h < .05 for h in hs) else '否'}")
