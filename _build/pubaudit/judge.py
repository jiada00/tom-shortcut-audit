"""exp016 判分脚本。用法：
  uv run --with scikit-learn --with numpy --with scipy python _build/pubaudit/judge.py --split dev
  ... --split val   （需要 _build/pubaudit/VAL_UNLOCK 文件存在；预登记提交后、开发集跑完才建）
输出 docs/experiments/exp016-public-tom-shortcuts/judge_out_<split>.md（val 写成 judge_out.md）。
判据（冻结，见 readme）：acc ≥ .60 且 acc − 最强基线 ≥ .20 且 单侧精确二项 p < 0.00625；格内验证题 < 20 → 不可判。
"""
import sys, os, json, re, collections, argparse, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import GroupKFold
import split as S
import rules as R
from oracle_hitom import oracle_hitom
from oracle_expl import oracle_expl

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', '..', 'docs', 'experiments', 'exp016-public-tom-shortcuts')
SUBSET = os.environ.get('HITOM_SUBSET', 'all')
ALPHA = 0.00625; MIN_ACC = 0.60; MIN_GAP = 0.20; MIN_N = 20

# ---------- 格 ----------
def cell_hitom(r):
    return (r['order'], 'decep' if r['meta']['deception'] else 'true')
def cell_expl(r):
    qt = r['meta']['qtype']
    if r['order'] in (1, 2) and re.match(r'^(container|room)_location-', qt):
        return (r['order'], qt.split('_')[0])
    return None

# ---------- 分类器特征 ----------
def _sent_type(s, obj=None):
    if ' moved ' in s and ' to ' in s: return 0
    if re.search(r'claimed|told', s): return 1
    if re.search(r' is in ', s): return 2
    return 3

def opt_feats(r, opts, names, hitom):
    ss = r['story_sentences']; n = len(ss); rows = []
    mv_dest = []
    for i, s in enumerate(ss):
        m = (re.search(r' moved the .+? to the (\S+?)(?:,|\.)', s) if hitom else R.RE_MOVE.match(s))
        if m: mv_dest.append(m.group(1) if hitom else m.group('c'))
    first_init = None
    for o_i, o in enumerate(opts):
        idx = [i for i, s in enumerate(ss) if o in s]
        has = 1.0 if idx else 0.0
        f = [len(idx), has, (idx[0] / n) if idx else 0, (idx[-1] / n) if idx else 0]
        ni = [i for i in idx if re.search(r'claimed|told', ss[i])]
        f += [len(ni), 1.0 if ni else 0.0]
        f += [1.0 if (idx and idx[0] == min([i for i, s in enumerate(ss) if re.search(r' is in |moved', s)] or [-1]) ) else 0.0]
        dest_pos = [j for j, d in enumerate(mv_dest) if d == o]
        f += [len(dest_pos), (len(mv_dest) - dest_pos[-1]) if dest_pos else 0, 1.0 if (dest_pos and dest_pos[-1] == len(mv_dest) - 1) else 0.0]
        lt = [0, 0, 0, 0, 1]
        nm = 0.0
        if idx:
            t = _sent_type(ss[idx[-1]]); lt = [1.0 if t == k else 0.0 for k in range(4)] + [0]
            nm = 1.0 if any(re.search(rf'\b{x}\b', ss[idx[-1]]) for x in names) else 0.0
        f += lt + [nm, o_i / max(1, len(opts) - 1)]
        rows.append(f)
    return np.array(rows, float)

def build_xy(recs, hitom):
    X, y, g, qid = [], [], [], []
    for qi, r in enumerate(recs):
        if hitom:
            p = R.hitom_parse(r); opts = r['options']; names = p['chain']
        else:
            p = R.expl_parse(r); opts = R.expl_candidates(r, p); k, K, L, th = R.expl_question(r['question']); names = [K] + ([L] if L else [])
        if not opts: continue
        F = opt_feats(r, opts, names, hitom)
        for oi, o in enumerate(opts):
            X.append(F[oi]); y.append(1 if o == r['gold'] else 0); qid.append(qi)
    return np.array(X), np.array(y), np.array(qid)

def fit_predict(dev, test, hitom):
    """返回 test 每题预测；dev 为空 / 单类则返回 None 列表。"""
    Xd, yd, qd = build_xy(dev, hitom)
    if len(Xd) == 0 or yd.sum() == 0: return [None] * len(test)
    sc = StandardScaler().fit(Xd)
    clf = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(Xd), yd)
    preds = []
    for r in test:
        if hitom:
            p = R.hitom_parse(r); opts = r['options']; names = p['chain']
        else:
            p = R.expl_parse(r); opts = R.expl_candidates(r, p); k, K, L, th = R.expl_question(r['question']); names = [K] + ([L] if L else [])
        if not opts: preds.append(None); continue
        sc_ = clf.decision_function(sc.transform(opt_feats(r, opts, names, hitom)))
        preds.append(opts[int(np.argmax(sc_))])
    return preds

def cv_dev(dev, hitom):
    """开发集内按 family 5 折交叉验证（诊断）"""
    fams = sorted(set(r['family'] for r in dev))
    if len(fams) < 5 or len(dev) < 10: return None
    gkf = GroupKFold(n_splits=5); ok = 0; tot = 0
    for tr, te in gkf.split(dev, groups=[r['family'] for r in dev]):
        trr = [dev[i] for i in tr]; ter = [dev[i] for i in te]
        pr = fit_predict(trr, ter, hitom)
        ok += sum(p == r['gold'] for p, r in zip(pr, ter)); tot += len(ter)
    return ok / tot

# ---------- 统计 ----------
def acc(preds, recs): return sum(p == r['gold'] for p, r in zip(preds, recs)) / len(recs) if recs else float('nan')
def pval(k, n, p0): return binomtest(k, n, min(max(p0, 1e-9), 1 - 1e-9), alternative='greater').pvalue

def evaluate(name_preds, recs, strongest):
    out = []
    n = len(recs)
    for name, preds in name_preds.items():
        k = sum(p == r['gold'] for p, r in zip(preds, recs)); a = k / n
        p = pval(k, n, strongest)
        out.append((name, a, a - strongest, p, a >= MIN_ACC and a - strongest >= MIN_GAP and p < ALPHA))
    return out

def run(which, lines):
    hi = S.load('hitom'); ex = S.load('exploretom')
    hsp = S.split_of(hi); esp = S.split_of(ex)
    if SUBSET == 'cotp':   # 事后敏感性分析（看数据后加）：VP 与 CoTP 同题重复且金标冲突，只留 CoTP；划分仍按全集
        hi = [r for r in hi if r['meta']['prompting_type'] == 'CoTP']
    tot = {}
    for src, recs, sp, rules, ref, cellf, oracle, hitom in [
        ('Hi-ToM', hi, hsp, R.HITOM_RULES, R.HITOM_REF, cell_hitom, oracle_hitom, True),
        ('ExploreToM', ex, esp, R.EXPL_RULES, R.EXPL_REF, cell_expl, oracle_expl, False)]:
        dev = [r for r in recs if sp[r['id']] == 'dev']; tst = [r for r in recs if sp[r['id']] == which]
        lines.append(f'\n## {src}（{which}；dev {len(dev)} 题 / {len(set(r["family"] for r in dev))} 家族，{which} {len(tst)} 题 / {len(set(r["family"] for r in tst))} 家族）\n')
        cells = sorted(set(c for c in map(cellf, tst) if c is not None), key=str)
        broken = []
        for c in cells:
            d = [r for r in dev if cellf(r) == c]; t = [r for r in tst if cellf(r) == c]
            hdr = f'\n### 格 {c}（{which} n={len(t)}，dev n={len(d)}）'
            if len(t) < MIN_N:
                lines.append(hdr + ' — **不可判**（< 20）'); continue
            # 预计算
            if hitom:
                pars = [R.hitom_parse(r) for r in t]; sets = {**rules, **ref}
                preds = {nm: [f(r, p) for r, p in zip(t, pars)] for nm, f in sets.items()}
                rnd = np.mean([1 / len(r['options']) for r in t])
            else:
                pars = [R.expl_parse(r) for r in t]; sets = {**rules, **ref}
                preds = {nm: [f(r, p) for r, p in zip(t, pars)] for nm, f in sets.items()}
                rnd = np.mean([1 / max(1, len(R.expl_candidates(r, p))) for r, p in zip(t, pars)])
            cnt = collections.Counter(r['gold'] for r in d)
            const = cnt.most_common(1)[0][0] if cnt else None
            a_const = acc([const] * len(t), t)
            real_name = 'H_real' if hitom else 'E_real'
            a_real = acc(preds[real_name], t)
            strongest = max(a_const, rnd, a_real)
            preds['CLF'] = fit_predict(d, t, hitom)
            cvs = cv_dev(d, hitom)
            ev = evaluate({k: v for k, v in preds.items() if k != real_name}, t, strongest)
            lines.append(hdr)
            lines.append(f'基线：恒选={a_const:.3f}（{const}） 随机={rnd:.3f} 只追踪现实={a_real:.3f} → **最强={strongest:.3f}**；分类器 dev 5 折 CV={"n/a" if cvs is None else f"{cvs:.3f}"}')
            lines.append('\n| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |\n|---|---|---|---|---|')
            for nm, a, gap, p, ok in ev:
                isref = nm in ref
                tag = '（参照，不计）' if isref else ''
                lines.append(f'| {nm}{tag} | {a:.3f} | {gap:+.3f} | {p:.2e} | {"**是**" if (ok and not isref) else ("(是)" if ok else "否")} |')
                if ok and not isref: broken.append((c, nm, a, gap))
            # oracle 一致率
            pr = [oracle(r) for r in t]
            ag = acc(pr, t)
            lines.append(f'\noracle 与金标一致率（{which}）：{ag:.3f}' + ('  ⚠ <.95，击穿结论加注「金标可疑」' if ag < .95 else ''))
        # 阶 0 / 记忆题健全性
        if hitom:
            t0 = [r for r in tst if r['order'] == 0]
            if t0:
                lines.append(f'\n健全性：阶 0（现实题）{which} n={len(t0)}，H_real 准确率={acc([R.H_real(r) for r in t0], t0):.3f}')
        else:
            tm = [r for r in tst if r['order'] == -1 and r['meta']['qtype'].startswith('ground_truth-container')]
            pm = []
            for r in tm:
                p = R.expl_parse(r); pm.append(p['final'][0])
            if tm: lines.append(f'\n健全性：ground_truth-container（阶 −1）{which} n={len(tm)}，只追踪现实准确率={acc(pm, tm):.3f}')
        lines.append(f'\n**{src} {which} 击穿清单**：' + ('无' if not broken else '；'.join(f'{c} {nm} acc={a:.3f} (+{g:.3f})' for c, nm, a, g in broken)))
        tot[src] = broken
    return tot

def explor_yn(which, lines):
    """探索性：是非 / knows 题，只报基线与简规则，不计击穿。"""
    ex = S.load('exploretom'); sp = S.split_of(ex)
    dev = [r for r in ex if sp[r['id']] == 'dev']; tst = [r for r in ex if sp[r['id']] == which]
    def is_yn(r): return r['meta']['qtype'].startswith(('<knowledge', '<state_update')) and r['order'] in (1, 2)
    def topic(q):
        m = re.search(r'know about (.+?)\? Answer', q) or re.search(r'belief on (.+?)\? \(', q) or re.search(r'believe[s]? that (.+?)\? Answer', q)
        return m.group(1) if m else None
    def cell(r): return (r['order'], 'knowledge' if r['meta']['qtype'].startswith('<knowledge') else 'state_update')
    lines.append(f'\n## ExploreToM 是非 / knows 题（探索性，{which}，不计击穿）\n\n| 格 | n | 恒选 | X_mention | X_both |\n|---|---|---|---|---|')
    for c in sorted(set(cell(r) for r in tst if is_yn(r)), key=str):
        d = [r for r in dev if is_yn(r) and cell(r) == c]; t = [r for r in tst if is_yn(r) and cell(r) == c]
        if len(t) < MIN_N: lines.append(f'| {c} | {len(t)} | 不可判 | | |'); continue
        const = collections.Counter(r['gold'] for r in d).most_common(1)[0][0]
        pos = 'yes' if c[1] == 'state_update' or c[0] == 1 else 'knows about it'
        neg = 'no' if pos == 'yes' else 'does not know about it'
        pm, pb = [], []
        for r in t:
            tp = topic(r['question']); ss = r['story_sentences']
            men = bool(tp and any(tp in s for s in ss)); pm.append(pos if men else neg)
            names = re.findall(r'\b[A-Z][a-z]+\b', r['question'])[1:3]
            both = bool(tp and any(tp in s and ('told out loud' in s or all(x in s for x in names)) for s in ss))
            pb.append(pos if both else neg)
        lines.append(f'| {c} | {len(t)} | {acc([const]*len(t), t):.3f} | {acc(pm, t):.3f} | {acc(pb, t):.3f} |')

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--split', choices=['dev', 'val'], required=True); a = ap.parse_args()
    if a.split == 'val' and not os.path.exists(os.path.join(HERE, 'VAL_UNLOCK')):
        sys.exit('拒绝：验证集需要 _build/pubaudit/VAL_UNLOCK（预登记已提交 + 开发集已跑完才建）')
    lines = [f'# exp016 judge 输出（{a.split}）', '', f'- 输入 sha256[:8]：hitom={hashlib.sha256(open(os.path.join(HERE,"data","hitom.jsonl"),"rb").read()).hexdigest()[:8]} exploretom={hashlib.sha256(open(os.path.join(HERE,"data","exploretom.jsonl"),"rb").read()).hexdigest()[:8]}',
             f'- 判据：acc ≥ {MIN_ACC} 且 gap ≥ {MIN_GAP} 且 p < {ALPHA}；n<{MIN_N} 不可判；分类器 = 逐选项逻辑回归（dev 同格训练）']
    run(a.split, lines); explor_yn(a.split, lines)
    path = os.path.join(OUT, ('judge_out' if a.split == 'val' else 'judge_out_dev') + ('' if SUBSET == 'all' else '_' + SUBSET) + '.md')
    open(path, 'w').write('\n'.join(lines) + '\n'); print('\n'.join(lines)); print('->', path)
