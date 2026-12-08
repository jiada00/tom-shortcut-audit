"""固定种子按 family 划分开发/验证。seed=16；排序后的 family 列表用 random.Random(16) 洗牌，前一半 dev。"""
import json, random, os
D = os.path.join(os.path.dirname(__file__), 'data')
SEED = 16
def load(name):
    return [json.loads(l) for l in open(f'{D}/{name}.jsonl')]
def split_of(recs):
    fams = sorted(set(r['family'] for r in recs))
    random.Random(SEED).shuffle(fams)
    dev = set(fams[:len(fams)//2])
    return {r['id']: ('dev' if r['family'] in dev else 'val') for r in recs}
def load_split(name, which):
    recs = load(name); sp = split_of(recs)
    return [r for r in recs if sp[r['id']] == which]
if __name__ == '__main__':
    import collections
    for n in ['hitom', 'exploretom']:
        recs = load(n); sp = split_of(recs)
        print(n, collections.Counter((r['order'], sp[r['id']]) for r in recs).most_common()[:20] if False else sorted(collections.Counter((r['order'], sp[r['id']]) for r in recs).items()))
