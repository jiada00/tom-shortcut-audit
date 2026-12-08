"""A8：C2 换种子重划 dev/val 重跑（Hi-ToM：exp016 judge；ToMBench：exp018 audit P 切片）。
不改原代码：只在包装层改种子（split.SEED / tomb.SEED）、改输出目录，判据常数原样沿用。
预登记：[internal task record, unpublished]（先于本脚本任何新种子结果提交）。
用法：python _build/gapa/a8/resplit.py [--check]   --check 只跑原种子（16 / 18），核对与原输出一致。
"""
import sys, os, json, argparse, importlib, collections
HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.path.abspath(os.environ.get('TOMAUDIT_ROOT', '.'))   # 数据在主目录 _build/ 下
PUB = os.path.join(MAIN, '_build', 'pubaudit'); HUM = os.path.join(MAIN, '_build', 'humaudit')
OUT = os.path.join(HERE, 'out')
SEEDS16 = list(range(1601, 1621)); SEEDS18 = list(range(1801, 1821))

def hitom(seeds, subset):
    sys.path.insert(0, PUB)
    S = importlib.import_module('split'); J = importlib.import_module('judge')
    J.SUBSET = subset; res = {}
    for sd in seeds:
        S.SEED = sd; lines = []
        tot = J.run('val', lines)
        open(os.path.join(OUT, f'hitom_{subset}_s{sd}.md'), 'w').write('\n'.join(lines) + '\n')
        res[sd] = {src: [[str(c), nm, round(a, 4), round(g, 4)] for c, nm, a, g in b] for src, b in tot.items()}
    sys.path.remove(PUB)
    return res

def tombench(seeds, lang):
    sys.path.insert(0, HUM)
    T = importlib.import_module('tomb'); A = importlib.import_module('audit')
    raws = T.load_raw(); res = {}
    for sd in seeds:
        T.SEED = sd; sm = T.split_map(raws); lines = []
        P = T.build_P(raws, lang)
        b = A.run_P(P, sm, 'val', lines, lang)
        open(os.path.join(OUT, f'tombench_{lang}_s{sd}.md'), 'w').write('\n'.join(lines) + '\n')
        res[sd] = [[str(c), nm, round(a, 4), round(g, 4)] for c, nm, a, g in b]
    sys.path.remove(HUM)
    return res

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--check', action='store_true'); a = ap.parse_args()
    s16 = [16] if a.check else SEEDS16; s18 = [18] if a.check else SEEDS18
    R = {'hitom_cotp': hitom(s16, 'cotp'), 'hitom_all': hitom(s16, 'all'),
         'tombench_zh': tombench(s18, 'zh'), 'tombench_en': tombench(s18, 'en')}
    fn = 'check.json' if a.check else 'resplit.json'
    json.dump(R, open(os.path.join(OUT, fn), 'w'), ensure_ascii=False, indent=1)
    print('wrote', fn)
