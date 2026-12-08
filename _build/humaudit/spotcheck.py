"""exp018 抽查：每个击穿格抽 5 题（规则 R_init 选了哪个选项、该选项在故事哪句）；塌缩角色解析抽 20 题。
  uv run --with scikit-learn --with numpy --with scipy python _build/humaudit/spotcheck.py
固定种子 18，输出 docs/experiments/exp018-human-written-tom-audit/spotcheck_val.md（人工核对栏待填）。"""
import sys, os, random, re
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import tomb as T, audit as A
OUT = os.path.join(HERE, '..', '..', 'docs', 'experiments', 'exp018-human-written-tom-audit', 'spotcheck_val.md')
raws = T.load_raw(); sm = T.split_map(raws)
BREACH = [('con', 'a1_L'), ('con', 'a2_L'), ('con', 'a2_M'), ('loc', 'a1_L'), ('loc', 'a2_L'), ('loc', 'a2_M')]
def sent(it, o):
    ss = re.split(r'(?<=[。.!！？?])\s*', it['story']); k = o if it['lang'] == 'zh' else o.lower()
    hit = [s for s in ss if k in (s if it['lang'] == 'zh' else s.lower())]
    return hit[0][:70] if hit else '(无)'
L = ['# exp018 抽查（val，seed 18）', '', '「规则读到」= R_init 选中的选项 + 该选项在故事里首次出现的句子；「人工核对」栏由跑本脚本后逐条肉眼填 ✓/✗。', '']
rng = random.Random(18); allbad = 0; tot = 0
for lang in ('zh', 'en'):
    P = [r for r in T.build_P(raws, lang) if r['qt'] and sm.get(r['story_id']) == 'val']
    for sl, qt in BREACH:
        its = [r for r in P if r['slice'] == sl and r['qt'] == qt]; pick = rng.sample(its, min(5, len(its)))
        L.append(f'\n## {lang} · {sl} · {qt}\n')
        for r in pick:
            S = A.R_init(r); g = T.LET.index(r['gold']) if r['gold'] in T.LET else -1
            ch = [r['options'][i] for i in S]; ok = g in S; tot += 1; allbad += (not ok)
            L.append(f"- {r['id']} 问：{r['question'][-45:]} | 金标={r['options'][g] if g>=0 else None} 规则选={ch} {'✓' if ok else '✗'} | 句：{sent(r, ch[0]) if ch else ''} | 人工核对：")
L.append(f'\n击穿格抽样 {tot} 题，R_init 命中 {tot-allbad}。\n')
L.append('## 角色解析抽查（塌缩用，各语言 10 题，全部 P 题中随机）\n')
for lang in ('zh', 'en'):
    P = [r for r in T.build_P(raws, lang) if r['qt']]
    for r in rng.sample(P, 10):
        L.append(f"- {lang} {r['id']} 问：{r['question']} → 类型={r['qt']} 链={r['chain']} | 故事 M/L={r['parsed']['M']}/{r['parsed']['L']} 金标角色={r['roles'][T.LET.index(r['gold'])] if r['gold'] in T.LET else None} | 人工核对：")
open(OUT, 'w').write('\n'.join(L) + '\n'); print(f'hit {tot-allbad}/{tot}'); print('->', OUT)
