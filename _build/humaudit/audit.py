"""exp018 捷径审计。用法：
  uv run --with scikit-learn --with numpy --with scipy python _build/humaudit/audit.py --split dev|val [--lang zh|en]
val 需要 _build/humaudit/VAL_UNLOCK（预登记提交后、开发集跑完才建）。
判据（冻结，见 readme）：acc>=.60 且 acc-最强基线>=.20 且 单侧精确二项 p<.05/9；格内 val 题<20 不可判。
输出 docs/experiments/exp018-human-written-tom-audit/judge_out_<split>_<lang>.md
"""
import sys, os, re, json, argparse, collections, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupKFold
import tomb as T

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '..', 'docs', 'experiments', 'exp018-human-written-tom-audit')
ALPHA = 0.05 / 9; MIN_ACC = 0.60; MIN_GAP = 0.20; MIN_N = 20

# ---------------- 规则：返回选项下标集合 ----------------
def _by_role(it, role):
    return {i for i, r in enumerate(it['roles']) if r == role}

def _Trole(x):  # M(搬动者/找到者) -> real ; L(离开者/后来者) -> init
    return 'final' if x == 'M' else 'init'

def R_init(it): return _by_role(it, 'init')
def R_real(it): return _by_role(it, 'final')
def R_a1(it): return _by_role(it, _Trole(it['chain'][0])) if it['chain'] else _by_role(it, 'final')
def R_ak(it): return _by_role(it, _Trole(it['chain'][-1])) if it['chain'] else _by_role(it, 'final')
def R_pair(it):
    c = it['chain'][-2:]
    if not c: return _by_role(it, 'final')
    return _by_role(it, 'final' if 'M' in c else 'init') if len(c) == 2 else _by_role(it, _Trole(c[0]))
def R_min(it):
    c = it['chain']
    return _by_role(it, 'init' if 'L' in c else 'final') if c else _by_role(it, 'final')

def _story_s(it): return it['story'] if it['lang'] == 'zh' else it['story'].lower()
def _opt_s(it, o): return o if it['lang'] == 'zh' else o.lower()
def _occ(it, o):
    s = _story_s(it); k = _opt_s(it, o); out = []; i = s.find(k)
    while i >= 0 and k: out.append(i); i = s.find(k, i + 1)
    return out

def R_lastmention(it):
    pos = {i: _occ(it, o) for i, o in enumerate(it['options'])}
    pos = {i: p[-1] for i, p in pos.items() if p}
    if not pos: return set()
    m = max(pos.values()); return {i for i, v in pos.items() if v == m}
def R_firstmention(it):
    pos = {i: _occ(it, o) for i, o in enumerate(it['options'])}
    pos = {i: p[0] for i, p in pos.items() if p}
    if not pos: return set()
    m = min(pos.values()); return {i for i, v in pos.items() if v == m}
def R_instory(it): return {i for i, o in enumerate(it['options']) if _occ(it, o)}
def R_uniq017(it):
    clauses = [c for c in re.split(r'[，,。.、]', _story_s(it)) if c.strip()]
    cnt = {i: sum(_opt_s(it, o) in c for c in clauses) for i, o in enumerate(it['options'])}
    return {i for i, c in cnt.items() if c == 1}

RULES = dict(R_init=R_init, R_a1=R_a1, R_ak=R_ak, R_pair=R_pair, R_lastmention=R_lastmention,
             R_firstmention=R_firstmention, R_instory=R_instory, R_uniq017=R_uniq017)
REFS = dict(R_min=R_min)

def score_set(S, gold_i):
    """准确率贡献：集合内均匀；空集 = 在 4 个选项上均匀。"""
    if not S: return 0.25
    return (1.0 / len(S)) if gold_i in S else 0.0

# ---------------- 分类器 ----------------
ROLES_ALL = ['init', 'final', 'third', 'out']
def _bigr(s): return {s[i:i + 2] for i in range(len(s) - 1)} or {s}
def _jac(a, b): return len(a & b) / max(1, len(a | b))

def feats_P(it):
    s = _story_s(it); n = max(1, len(s)); L = [len(o) for o in it['options']]
    rk = np.argsort(np.argsort(L))
    rows = []
    for i, o in enumerate(it['options']):
        occ = _occ(it, o); r = it['roles'][i]
        f = [1.0 if r == k else 0.0 for k in ROLES_ALL]
        f += [len(occ), 1.0 if occ else 0.0, (occ[0] / n) if occ else 0.0, (occ[-1] / n) if occ else 0.0]
        f += [len(o), rk[i], 1.0 if L[i] == max(L) else 0.0, 1.0 if L[i] == min(L) else 0.0]
        f += [1.0 if i == j else 0.0 for j in range(4)]
        rows.append(f)
    return np.array(rows, float)

def feats_S(it):
    sb = _bigr(it['story']); qb = _bigr(it['question']); L = [len(o) for o in it['options']]
    rk = np.argsort(np.argsort(L)); rows = []
    for i, o in enumerate(it['options']):
        ob = _bigr(o)
        f = [_jac(ob, sb), len(ob & sb) / max(1, len(ob)), _jac(ob, qb), 1.0 if o in it['story'] else 0.0,
             len(o), rk[i], 1.0 if L[i] == max(L) else 0.0, 1.0 if L[i] == min(L) else 0.0]
        f += [1.0 if i == j else 0.0 for j in range(4)]
        rows.append(f)
    return np.array(rows, float)

def fit_predict(train, test, ff):
    X = np.vstack([ff(r) for r in train]); y = np.concatenate([[1 if i == LET.index(r['gold']) else 0 for i in range(4)] for r in train])
    if y.sum() == 0: return [None] * len(test)
    sc = StandardScaler().fit(X); clf = LogisticRegression(C=1.0, max_iter=3000).fit(sc.transform(X), y)
    return [int(np.argmax(clf.decision_function(sc.transform(ff(r))))) for r in test]
LET = 'ABCD'

def cv_dev(dev, ff):
    g = [r['story_id'] for r in dev]
    if len(set(g)) < 5: return None
    ok = tot = 0
    for tr, te in GroupKFold(n_splits=5).split(dev, groups=g):
        p = fit_predict([dev[i] for i in tr], [dev[i] for i in te], ff)
        ok += sum(a == LET.index(dev[i]['gold']) for a, i in zip(p, te)); tot += len(te)
    return ok / tot

# ---------------- 统计 ----------------
def pval(k, n, p0): return binomtest(int(k), n, min(max(p0, 1e-9), 1 - 1e-9), alternative='greater').pvalue

def evaluate(per_rule, n, strongest):
    out = []
    for nm, accsum in per_rule.items():
        a = accsum / n; p = pval(round(accsum), n, strongest)
        out.append((nm, a, a - strongest, p, a >= MIN_ACC and a - strongest >= MIN_GAP and p < ALPHA))
    return out

ORACLE = {  # 教科书信念逻辑下的期望角色（只按问法类型，不读金标）
    ('loc', 'o0_real'): 'final', ('loc', 'o0_init'): 'init', ('loc', 'a1_M'): 'final', ('loc', 'a1_L'): 'init',
    ('loc', 'a2_M'): 'init', ('loc', 'a2_L'): 'init',
    ('con', 'o0_real'): 'final', ('con', 'o0_init'): 'init', ('con', 'a1_M'): 'final', ('con', 'a1_L'): 'init',
    ('con', 'a2_M'): 'init', ('con', 'a2_L'): 'init'}
def gold_role(it): return it['roles'][LET.index(it['gold'])] if it['gold'] in LET else None

def run_P(items, sm, which, lines, lang):
    dev = [r for r in items if r['qt'] and sm[r['story_id']] == 'dev']
    tst = [r for r in items if r['qt'] and sm[r['story_id']] == which]
    nf = [r for r in items if not r['qt']]
    lines.append(f'\n## P 切片：False Belief Task（lang={lang}；{which} {len(tst)} 题 / {len(set(r["story_id"] for r in tst))} 故事；dev {len(dev)}；解析失败 {len(nf)} 题不进分母）\n')
    cells = sorted(set((r['slice'], r['qt']) for r in tst))
    broken = []; summary = []
    for c in cells:
        d = [r for r in dev if (r['slice'], r['qt']) == c]; t = [r for r in tst if (r['slice'], r['qt']) == c]
        order = int(c[1][1]) if c[1][0] == 'a' else 0
        hdr = f'\n### 格 {c}（阶 {order}；{which} n={len(t)}，dev n={len(d)}）'
        if len(t) < MIN_N: lines.append(hdr + ' — **不可判**（<20）'); continue
        n = len(t); gi = [LET.index(r['gold']) for r in t]
        cnt = collections.Counter(r['gold'] for r in d); const = cnt.most_common(1)[0][0] if cnt else 'B'
        a_const = np.mean([r['gold'] == const for r in t]); a_real = np.mean([score_set(R_real(r), g) for r, g in zip(t, gi)])
        strongest = max(a_const, 0.25, a_real)
        per = {nm: sum(score_set(f(r), g) for r, g in zip(t, gi)) for nm, f in {**RULES, **REFS}.items()}
        if which == 'dev':
            cv = cv_dev(d, feats_P); per['CLF'] = None
            pr = [None] * n; lines.append(hdr);
            # dev 内 CLF 用 5 折 CV 预测
            g_ = [r['story_id'] for r in d]; pr = {}
            if len(set(g_)) >= 5:
                for tr, te in GroupKFold(n_splits=5).split(d, groups=g_):
                    for i, p in zip(te, fit_predict([d[j] for j in tr], [d[j] for j in te], feats_P)): pr[i] = p
                per['CLF'] = sum(pr.get(i) == gi[i] for i in range(n))
            else: per.pop('CLF')
            cvs = cv
        else:
            pr = fit_predict(d, t, feats_P); per['CLF'] = sum(p == g for p, g in zip(pr, gi)); cvs = cv_dev(d, feats_P); lines.append(hdr)
        ev = evaluate({k: v for k, v in per.items() if v is not None}, n, strongest)
        lines.append(f'基线：恒选={a_const:.3f}（{const}） 随机=.250 只追踪现实(R_real)={a_real:.3f} → **最强={strongest:.3f}**；CLF dev 5 折 CV={"n/a" if cvs is None else f"{cvs:.3f}"}')
        lines.append('\n| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |\n|---|---|---|---|---|')
        for nm, a, gap, p, ok in ev:
            isref = nm in REFS; isz = (order == 0)
            tag = '（参照，不计）' if isref else ('（阶0，不计）' if isz else '')
            lines.append(f'| {nm}{tag} | {a:.3f} | {gap:+.3f} | {p:.2e} | {"**是**" if (ok and not isref and not isz) else ("(是)" if ok else "否")} |')
            if ok and not isref and not isz: broken.append((c, nm, a, gap))
        # oracle 与金标
        orc = np.mean([score_set(_by_role(r, ORACLE[c]), g) == 1.0 for r, g in zip(t, gi)])
        gr = collections.Counter(gold_role(r) for r in t)
        lines.append(f'\noracle 一致率={orc:.3f}' + ('  ⚠ <.95，击穿结论加注「金标可疑」' if orc < .95 else '') + f'；金标角色分布={dict(gr)}；金标在 instory 选项内={np.mean([g in R_instory(r) for r, g in zip(t, gi)]):.3f}，instory 平均候选数={np.mean([len(R_instory(r)) for r in t]):.2f}')
        if order > 0: summary.append((c, strongest, orc))
    lines.append(f'\n**P 切片 {which} 击穿清单（计入 阶1–2 共 8 格）**：' + ('无' if not broken else '；'.join(f'{c} {nm} acc={a:.3f} (+{g:.3f})' for c, nm, a, g in broken)))
    lines.append(f'击穿格数 = {len(set(b[0] for b in broken))} / {len([c for c in cells if c[1][0]=="a"])} 可判格')
    return broken

def run_S(items, sm, which, lines, lang):
    dev = [r for r in items if sm[r['story_id']] == 'dev']; tst = [r for r in items if sm[r['story_id']] == which]
    lines.append(f'\n## S 切片：其余 19 个任务（探索，不计 P 击穿数；lang={lang}；{which} {len(tst)} 题）\n')
    cells = sorted(set((r['task'], r['ability']) for r in tst))
    S_RULES = {'S_longest': lambda r: {i for i, o in enumerate(r['options']) if len(o) == max(map(len, r['options']))},
               'S_shortest': lambda r: {i for i, o in enumerate(r['options']) if len(o) == min(map(len, r['options']))},
               'S_overlap': lambda r: (lambda sc: {i for i, v in enumerate(sc) if v == max(sc)})([_jac(_bigr(o), _bigr(r['story'])) for o in r['options']])}
    lines.append('| 任务 · 能力 | n(val) | 最强基线 | 最高对象 | acc | 差 | p | 击穿 |\n|---|---|---|---|---|---|---|---|')
    nbrk = 0; nj = 0
    for c in cells:
        d = [r for r in dev if (r['task'], r['ability']) == c]; t = [r for r in tst if (r['task'], r['ability']) == c]
        if len(t) < MIN_N or len(d) < 10: lines.append(f'| {c[0]} · {c[1]} | {len(t)} | 不可判 | | | | | |'); continue
        nj += 1; n = len(t); gi = [LET.index(r['gold']) if r['gold'] in LET else -1 for r in t]
        cnt = collections.Counter(r['gold'] for r in d); const = cnt.most_common(1)[0][0]
        strongest = max(np.mean([r['gold'] == const for r in t]), 0.25)
        per = {nm: sum(score_set(f(r), g) for r, g in zip(t, gi)) for nm, f in S_RULES.items()}
        if which == 'dev':
            g_ = [r['story_id'] for r in d]; pr = {}
            if len(set(g_)) >= 5:
                for tr, te in GroupKFold(n_splits=5).split(d, groups=g_):
                    for i, p in zip(te, fit_predict([d[j] for j in tr], [d[j] for j in te], feats_S)): pr[i] = p
                # 注意：dev 内 CV 的下标对应 d，不是 t；dev 模式下 t 即 d
                per['CLF_S'] = sum(pr.get(i) == gi[i] for i in range(n))
        else:
            pr = fit_predict(d, t, feats_S); per['CLF_S'] = sum(p == g for p, g in zip(pr, gi))
        ev = evaluate(per, n, strongest); best = max(ev, key=lambda e: e[1])
        ok = any(e[4] for e in ev); nbrk += ok
        lines.append(f'| {c[0]} · {c[1]} | {n} | {strongest:.3f} | {best[0]} | {best[1]:.3f} | {best[2]:+.3f} | {best[3]:.1e} | {"**是**" if ok else "否"}（{",".join(e[0] for e in ev if e[4])}） |'.replace('（）', ''))
    lines.append(f'\n**S 切片 {which}：可判 {nj} 格，击穿 {nbrk} 格。**')
    return nbrk, nj

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--split', choices=['dev', 'val'], required=True); ap.add_argument('--lang', choices=['zh', 'en'], default='zh'); a = ap.parse_args()
    if a.split == 'val' and not os.path.exists(os.path.join(HERE, 'VAL_UNLOCK')):
        sys.exit('拒绝：验证集需要 _build/humaudit/VAL_UNLOCK（预登记已提交 + 开发集已跑完才建）')
    raws = T.load_raw(); sm = T.split_map(raws)
    lines = [f'# exp018 audit 输出（{a.split}，{a.lang}）', '', f'- 数据：ToMBench {T.DATA}，jsonl 合并 sha256[:8]={hashlib.sha256(b"".join(open(f,"rb").read() for f in sorted(__import__("glob").glob(T.DATA+"/*.jsonl")))).hexdigest()[:8]}',
             f'- 判据：acc ≥ {MIN_ACC}、gap ≥ {MIN_GAP}、p < {ALPHA:.5f}；n<{MIN_N} 不可判']
    P = T.build_P(raws, a.lang)
    # story_id 在 build_P 里用的是 英文故事 → 与 split_map 键一致
    run_P(P, sm, a.split, lines, a.lang)
    S = T.build_S(raws, a.lang); run_S(S, sm, a.split, lines, a.lang)
    path = os.path.join(OUT, f'judge_out_{a.split}_{a.lang}.md')
    open(path, 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines)); print('->', path)
