"""exp015 v2 · G-c 特征消融（诊断，不是门）。用法：uv run --with scikit-learn python ablate_gc_v2.py <version>；口径：LR 开发→验证。"""
import sys, json
from pathlib import Path; H = Path(__file__).resolve().parent; sys.path.insert(0, str(H))
import gates_v2 as G
ver = sys.argv[1]
dev = [json.loads(l) for l in open(H / f'{ver}/dev.jsonl')]
val = [json.loads(l) for l in open(H / f'{ver}/val.jsonl')]
orig = G.feats_v2
def make(keep):
    def f(P, v, n, tgt, cit):
        d = orig(P, v, n, tgt, cit)
        if d is None: return None
        return {k: x for k, x in d.items() if keep(k)}
    return f
iscx = lambda k: '|' in k
variants = {
 'num(v1+ref)': lambda k: not iscx(k) and not k.startswith('R_'),
 'num+LFctx': lambda k: not k.startswith('R'),
 'num+Rctx': lambda k: not (k.startswith('L|') or k.startswith('F|')),
 'Rctx only': lambda k: k.startswith('R|'),
 'LFctx only': lambda k: k.startswith('L|') or k.startswith('F|'),
 'all': lambda k: True,
}
for name, keep in variants.items():
    G.feats_v2 = make(keep)
    rd, rv = G.build_xy(dev, 'v2'), G.build_xy(val, 'v2')
    res = G.G1.gc_pair_by_cell(G.gc_eval(rd, rv, 'LR'), val)
    vals = [res[c][0] for c in sorted(res)]
    br = sum(x > .4 for x in vals)
    print(f'{name:14s} mean {sum(vals)/len(vals):.2f} max {max(vals):.2f} 击穿格 {br}/24  ', ' '.join(f"{c}:{res[c][0]:.2f}" for c in sorted(res, key=lambda c:(int(c.split('-')[0][1:]),c))))
