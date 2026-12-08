"""每个击穿格（规则，非 CLF）在验证集随机抽 5 题（seed 16），输出规则读到的句子、规则答案、金标、oracle。"""
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import split as S, rules as R
from oracle_hitom import oracle_hitom
from judge import cell_hitom
recs = S.load_split('hitom', 'val')
rng = random.Random(16)
for cell, rn in [((1,'true'),'H_a1'), ((3,'decep'),'H_init'), ((3,'true'),'H_init'), ((4,'decep'),'H_init'), ((4,'true'),'H_init')]:
    pool = [r for r in recs if cell_hitom(r) == cell]
    print(f'\n## 格 {cell} 规则 {rn}')
    for r in rng.sample(pool, 5):
        p = R.hitom_parse(r); pred = R.HITOM_RULES[rn](r, p)
        print(f"- {r['id']} 问：{r['question']} | 金标={r['gold']} 规则={pred} {'✓' if pred==r['gold'] else '✗'} oracle={oracle_hitom(r)} | 首句={r['story_sentences'][1] if len(r['story_sentences'])>1 else ''} | 链={p['chain']} 离场表={ {k:v[-1] for k,v in p['exits'].items()} } 终位置={p['final']}")
