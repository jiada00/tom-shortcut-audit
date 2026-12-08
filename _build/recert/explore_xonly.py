"""探索（预登记外，事后）：exp010 每对的 y 版恒 r=1，故对级认证为 0；改看 x 版单版：x 版满阶的题上，order-reduce R 与 gates 基线的单版准确率。
用法：python explore_xonly.py   （复用 run_recert 的载入与规则）"""
import sys, collections, json
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import run_recert as R
pairs = R.load_pairs()
sc, _ = R.rule_scores(pairs)
# 对级得分含 y 版；单版 x 得分需重算 R：
import certify, os, runpy, contextlib, io
order = certify._order_mod(); sys.modules['replay'] = order
os.chdir(R.BUILD / 'order-reduce')
with contextlib.redirect_stdout(io.StringIO()):
    Rr = runpy.run_path(str(R.BUILD / 'order-reduce' / 'reduce.py'))['R']
nf = collections.defaultdict(lambda: [0, 0]); c = collections.defaultdict(lambda: [0, 0]); allx = collections.defaultdict(lambda: [0, 0])
for p in pairs:
    if p['corpus'] != 'exp010': continue
    ok = Rr(p['x']['story'], p['chain']) == p['x']['gold']
    allx[p['k']][1] += 1; allx[p['k']][0] += ok
    if not p['x']['cert']['full']:
        nf[p['k']][1] += 1; nf[p['k']][0] += ok
    if p['x']['cert']['full']:
        c[p['k']][1] += 1; c[p['k']][0] += ok
for k in sorted(c):
    print(f"{k}阶  x版满阶题 R 单版准确率 {c[k][0]}/{c[k][1]}   x版未满阶题 R 单版 {nf[k][0]}/{nf[k][1]}   x版全体 {allx[k][0]}/{allx[k][1]}")
