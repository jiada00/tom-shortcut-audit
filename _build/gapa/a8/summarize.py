"""A8 汇总（汇总代码写于新种子结果之后；标签门槛照 a8.md 预登记）：读 out/*.md（每种子一份），按格统计击穿次数 f 与关注规则的 acc 分布 → out/summary.md。"""
import os, re, glob, collections, statistics as st
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')
SETS = [('hitom_cotp', 'Hi-ToM CoTP-only', range(1601, 1621), 'H_init'), ('hitom_all', 'Hi-ToM 全 1200', range(1601, 1621), 'H_init'),
        ('tombench_zh', 'ToMBench P zh', range(1801, 1821), 'R_init'), ('tombench_en', 'ToMBench P en', range(1801, 1821), 'R_init')]
def lab(f): return '稳' if f >= 16 else ('脆' if f >= 8 else '掉线')
ORIG = {'hitom_cotp': 16, 'hitom_all': 16, 'tombench_zh': 18, 'tombench_en': 18}


def orig_broken(key):
    # 终审补（事后）：原种子下本来就没击穿的格，f 小不叫「掉线」，标「原未破」
    txt = open(os.path.join(OUT, f'{key}_s{ORIG[key]}.md')).read()
    if key.startswith('hitom'):
        txt = txt.split('## ExploreToM')[0]
    return {blk.split('（')[0].strip() for blk in re.split(r'\n### 格 ', txt)[1:] if '**是**' in blk}
L = ['# A8 汇总（resplit.py 输出；判据见 [internal task record, unpublished]）', '']
for key, name, seeds, main in SETS:
    brk = collections.Counter(); accs = collections.defaultdict(lambda: collections.defaultdict(list)); nval = collections.defaultdict(list); unj = collections.Counter()
    for sd in seeds:
        txt = open(os.path.join(OUT, f'{key}_s{sd}.md')).read()
        if key.startswith('hitom'):
            txt = txt.split('## ExploreToM')[0]
        for blk in re.split(r'\n### 格 ', txt)[1:]:
            cell = blk.split('（')[0].strip()
            if '不可判' in blk.split('\n')[0]:
                unj[cell] += 1; continue
            m = re.search(r'val n=(\d+)', blk); nval[cell].append(int(m.group(1)))
            hit = False
            for row in re.findall(r'^\| (\S+?)(?:（参照，不计）)? \| ([\d.]+) \| ([+\-\d.]+) \| (\S+) \| (\S+) \|$', blk, re.M):
                nm, a, g, p, b = row
                accs[cell][nm].append(float(a))
                if b == '**是**': hit = True
            brk[cell] += hit
    ob = orig_broken(key)
    L += [f'## {name}', '', f'格 | val n（中位） | 不可判次数 | 击穿 f/20 | 标签 | {main} acc 均值 [最小, 最大] | CLF acc 均值 [最小, 最大]', '|---|---|---|---|---|---|---|']
    for cell in sorted(set(nval) | set(unj)):
        def ds(nm):
            v = accs[cell].get(nm)
            return '—' if not v else f'{st.mean(v):.3f} [{min(v):.3f}, {max(v):.3f}]'
        f = brk[cell]; n = len(nval[cell])
        L.append(f'{cell} | {st.median(nval[cell]) if n else "—"} | {unj[cell]} | {f}/{n} | {"不计（阶 0 / 现实题）" if ("(0," in cell or "o0_" in cell) else ((lab(f) if cell in ob else "原未破") if n == 20 else "（可判 < 20 次）")} | {ds(main)} | {ds("CLF")}')
    L.append('')
open(os.path.join(OUT, 'summary.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
