# exp004(ladder)/exp005(hard)：检验「链上所有人都亲眼看见的最后一次挪动」这一非递归规则能答对多少高阶信念题
import json, re, sys, collections
def rule(r):
    chain = r.get('chain') or [r['target']]
    obj = r['obj']; story = r['story']
    loc = None; present = set(r['chars'])
    for s in re.split('[。]', story):
        for cl in [s]:
            m = re.search(rf'把{obj}(?:从(.+?)里拿出来，)?放进了(.+?)里', cl)
            if '走出了' in cl or '离开' in cl:
                for c in r['chars']:
                    if c in cl.split('走出了')[0] or c in cl.split('离开')[0]: present.discard(c)
            if '回到了' in cl:
                for c in r['chars']:
                    if c in cl.split('回到了')[0]: present.add(c)
            if not m: continue
            mover = cl.split('把')[0].split('，')[-1]
            if '挪的时候' in cl:
                tail = cl.split('挪的时候')[1]
                wit = {c for c in r['chars'] if re.search(c + '(?:也)?看着', tail)} | {mover}
            else:
                wit = set(present) | {mover}
            if all(c in wit for c in chain): loc = m.group(2)
    return loc
out = {}
for name in ('ladder', 'hard'):
    rs = [json.loads(l) for l in open(f'{name}/items.jsonl') if json.loads(l)['qkind'] == 'belief']
    pairs = collections.defaultdict(dict)
    for r in rs:
        pairs[(r['axis'], r['level'], r['pair_id'])][r['version']] = (rule(r) == r['answer'])
    c = collections.defaultdict(collections.Counter)
    for (ax, lv, _), d in pairs.items():
        c[(ax, lv)]['n'] += 1; c[(ax, lv)]['both'] += bool(d.get('x') and d.get('y'))
    out[name] = {f'{ax}-L{lv}': f"{v['both']}/{v['n']}" for (ax, lv), v in sorted(c.items())}
print(json.dumps(out, ensure_ascii=False, indent=1))
