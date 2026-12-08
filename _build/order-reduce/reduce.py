# 规则 R：答案 = 满足「x1 真实看见」且「发生在 x2..xK 中任何人可见地离场之前」的最后一次挪动的去处
import json, sys, collections
sys.path.insert(0, '../order')
import replay
V = replay._V
def R(story, chain):
    cast, ev = replay.parse(story)
    _, obs = replay._run(cast, ev, [chain[0]])
    T = len(ev)
    for p in chain[1:]:
        for i, e in enumerate(ev):
            if e['t'] == 'act' and e['actor'] == p and V[e['tid']]['sees'] is False and V[e['tid']]['visible']:
                T = min(T, i); break
    loc = None
    for i, e in enumerate(ev[:T]):
        if e['t'] in ('place', 'move') and chain[0] in obs[i]: loc = e['dest']
    return loc
items = [json.loads(l) for l in open('../order/items.jsonl')]
pairs = collections.defaultdict(dict)
for r in items:
    if r['qkind'] != 'main': continue
    ch = r['question'].replace('现在在哪里？', '').split('以为')[:-1]
    g = r['options'][r['gold_idx']]
    pairs[(r['level'], r['pair_id'])][r['version']] = R(r['story'], ch) == g
c = collections.defaultdict(collections.Counter)
for (lv, _), d in pairs.items():
    c[lv]['n'] += 1; c[lv]['both'] += d['x'] and d['y']
print({lv: f"{v['both']}/{v['n']}" for lv, v in sorted(c.items())})
