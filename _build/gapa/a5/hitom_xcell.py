"""A5：exp016 Hi-ToM（CoTP-only val，judge_out_cotp.md）跨格校正。原口径只在格内 Bonferroni（/8）。
这里把全部 Hi-ToM 格 × 计入击穿的对象（参照 H_min/H_max 不计）合成一族，做全局 Bonferroni 与 Holm。
用法：python3 _build/gapa/a5/hitom_xcell.py docs/experiments/exp016-public-tom-shortcuts/judge_out_cotp.md"""
import re, sys
txt = open(sys.argv[1]).read()
hi = txt.split("## Hi-ToM")[1].split("\n## ")[0]
rows = []
for blk in re.split(r"\n### 格 ", hi)[1:]:
    cell = blk.split("（")[0]
    for m in re.finditer(r"^\| (\S+) \| ([\d.]+) \| ([+-][\d.]+) \| ([\d.e+-]+) \| (\S+) \|$", blk, re.M):
        name, a, gap, p, hit = m.groups()
        if "参照" in name:
            continue
        rows.append((cell, name, float(a), float(gap), float(p), "是" in hit))
M = len(rows)
order = sorted(range(M), key=lambda i: rows[i][4])
holm, run = [0.0] * M, 0.0
for r, i in enumerate(order):
    run = max(run, (M - r) * rows[i][4]); holm[i] = min(1, run)
print(f"Hi-ToM CoTP-only val：{len(set(r[0] for r in rows))} 格 × 计分对象，共 M = {M} 检验（参照不计）")
print("格 | 对象 | acc | 差 | p | 全局 Bonferroni p | Holm p | 原判击穿 | 全局校正后（acc≥.6、差≥.2、Holm<.05）")
for i, (c, n, a, g, p, hit) in enumerate(rows):
    if p < .05 or hit:
        ok = a >= .6 and g >= .2 and holm[i] < .05
        print(f"{c} | {n} | {a:.3f} | {g:+.3f} | {p:.2e} | {min(1, p * M):.3g} | {holm[i]:.3g} | {'是' if hit else '否'} | {'是' if ok else '否'}")
