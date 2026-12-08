"""exp018 阶数塌缩检查（机算，无 AI 标注，无模型调用）。
  uv run --with scikit-learn --with numpy --with scipy python _build/humaudit/collapse.py
定义（冻结，见 readme）：题塌缩 ⇔ 金标 ∈ {real, init, T(a1), T(ak)} 四个「单次查表」输出之一。
报：= real / = init / = T(a1) / = T(ak) / 任一 的比例，及「机会水平」= 四输出的不同位置数 ÷ 候选数 的均值。
对象：ToMBench P 切片（zh/en，全部题，不分 dev/val，描述性）、Hi-ToM（CoTP-only，阶 1–4）、ExploreToM 地点题（阶 1–2）。
ToMBench 另报兄弟题塌缩（a2 金标是否等于同故事去外层 / 去内层的 a1 金标）。
输出 docs/experiments/exp018-human-written-tom-audit/collapse_out.md
"""
import sys, os, re, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', 'pubaudit'))
import numpy as np
import tomb as T
import audit as A
OUT = os.path.join(HERE, '..', '..', 'docs', 'experiments', 'exp018-human-written-tom-audit', 'collapse_out.md')

def pubaudit_data():
    import split as S
    cands = [os.environ.get('PUBAUDIT_DATA', ''), os.path.join(HERE, '..', 'pubaudit', 'data'),
             os.path.join(os.environ.get('TOMAUDIT_ROOT', '.'), '_build', 'pubaudit', 'data')]
    for c in cands:
        if c and os.path.exists(os.path.join(c, 'hitom.jsonl')):
            S.D = os.path.abspath(c); return S
    sys.exit('找不到 pubaudit/data（先在主仓库跑 _build/pubaudit/parse.py，或设 PUBAUDIT_DATA）')

def row(name, flags, chance):
    n = len(flags['any'])
    return f"| {name} | {n} | " + ' | '.join(f"{np.mean(flags[k]):.3f}" for k in ('real', 'init', 'a1', 'ak', 'any')) + f" | {np.mean(chance):.3f} |"

HDR = '| 对象 | n | =real | =init | =T(a1) | =T(ak) | **任一** | 机会水平 |\n|---|---|---|---|---|---|---|---|'

def tomb_part(lines):
    raws = T.load_raw()
    for lang in ('zh', 'en'):
        P = [r for r in T.build_P(raws, lang) if r['qt'] and r['qt'][0] == 'a']
        lines.append(f'\n### ToMBench（{lang}，P 切片全部阶 1–2 题，解析失败的不计）\n\n{HDR}')
        for sl in ('loc', 'con'):
            for order in (1, 2):
                for qt in sorted(set(r['qt'] for r in P if r['slice'] == sl and r['qt'][1] == str(order))):
                    its = [r for r in P if r['slice'] == sl and r['qt'] == qt]
                    fl = collections.defaultdict(list); ch = []
                    for r in its:
                        g = T.LET.index(r['gold']) if r['gold'] in T.LET else -1
                        outs = dict(real=A.R_real(r), init=A.R_init(r), a1=A.R_a1(r), ak=A.R_ak(r))
                        for k, S_ in outs.items(): fl[k].append(g in S_)
                        U = set().union(*outs.values()); fl['any'].append(g in U); ch.append(len(U) / 4)
                    lines.append(row(f'{sl} · {qt}（阶 {order}）', fl, ch))
        # 兄弟题塌缩
        by = collections.defaultdict(dict)
        for r in T.build_P(raws, lang):
            if r['qt']: by[(r['story_id'], r['slice'])][r['qt']] = r
        lines.append(f'\n兄弟题塌缩（{lang}，同故事，比较金标选项文本）：')
        for sl in ('loc', 'con'):
            for X in ('M', 'L'):
                a2 = f'a2_{X}'; Y = 'L' if X == 'M' else 'M'
                eo = ei = tot = 0
                for k, d in by.items():
                    if k[1] != sl or a2 not in d or f'a1_{X}' not in d or f'a1_{Y}' not in d: continue
                    g = lambda r: r['options'][T.LET.index(r['gold'])] if r['gold'] in T.LET else None
                    tot += 1; eo += g(d[a2]) == g(d[f'a1_{X}']); ei += g(d[a2]) == g(d[f'a1_{Y}'])
                lines.append(f'- {sl} · {a2}（外 {X} / 内 {Y}）：n={tot}；= 去内层的 a1_{X} 金标：{eo/max(1,tot):.3f}；= 去外层的 a1_{Y} 金标：{ei/max(1,tot):.3f}')

def pub_part(lines):
    import rules as R
    S = pubaudit_data()
    hi = [r for r in S.load('hitom') if r['meta']['prompting_type'] == 'CoTP']
    lines.append(f'\n### Hi-ToM（CoTP-only，{len(hi)} 题，全部题，描述性）\n\n{HDR}')
    for o in (1, 2, 3, 4):
        for dec in (False, True):
            its = [r for r in hi if r['order'] == o and bool(r['meta']['deception']) == dec]
            fl = collections.defaultdict(list); ch = []
            for r in its:
                p = R.hitom_parse(r); outs = dict(real=R.H_real(r, p), init=R.H_init(r, p), a1=R.H_a1(r, p), ak=R.H_ak(r, p))
                for k, v in outs.items(): fl[k].append(r['gold'] == v)
                fl['any'].append(r['gold'] in outs.values()); ch.append(len(set(outs.values())) / len(r['options']))
            lines.append(row(f'阶 {o} · {"欺骗" if dec else "真"}', fl, ch))
    ex = S.load('exploretom')
    lines.append(f'\n### ExploreToM（地点题 阶 1–2，{sum(1 for r in ex)} 题中取容器 / 房间题，全部题，描述性）\n\n{HDR}')
    for o in (1, 2):
        for kind in ('container', 'room'):
            its = [r for r in ex if r['order'] == o and re.match(rf'^{kind}_location-', r['meta']['qtype'])]
            fl = collections.defaultdict(list); ch = []
            for r in its:
                p = R.expl_parse(r); outs = dict(real=R.E_real(r, p), init=R.E_init(r, p), a1=R.E_K(r, p), ak=R.E_L(r, p))
                for k, v in outs.items(): fl[k].append(r['gold'] == v)
                fl['any'].append(r['gold'] in outs.values()); ch.append(len(set(outs.values())) / max(1, len(R.expl_candidates(r, p))))
            lines.append(row(f'阶 {o} · {kind}', fl, ch))

if __name__ == '__main__':
    lines = ['# exp018 阶数塌缩（机算）', '', '定义：金标 ∈ {real, init, T(a1), T(ak)} 即塌缩；「机会水平」= 这四个输出覆盖到的不同位置数 ÷ 候选数（覆盖本来就容易的程度）。Hi-ToM / ExploreToM 的 T(a1)/T(ak) 即 exp016 的 H_a1/H_ak、E_K/E_L。']
    tomb_part(lines); pub_part(lines)
    open(OUT, 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines)); print('->', OUT)
