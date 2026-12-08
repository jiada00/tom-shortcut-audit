"""exp018 ToMBench 读取、解析、划分。预登记见 docs/experiments/exp018-human-written-tom-audit/readme.md。
数据：$TOMAUDIT_CACHE/humaudit/tombench/repo/data/*.jsonl（MIT，仅评测）。
"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, glob, os, re, random

DATA = os.path.expanduser(_os.path.join(_TA_CACHE, "humaudit/tombench/repo/data"))
SEED = 18
LET = 'ABCD'

def norm_name(s):
    return re.sub(r'\s+', '', s).lower()

def load_raw():
    out = []
    for f in sorted(glob.glob(f'{DATA}/*.jsonl')):
        task = os.path.basename(f)[:-6]
        for i, l in enumerate(open(f)):
            d = json.loads(l)
            d['_task'] = task; d['_line'] = i
            out.append(d)
    return out

def to_item(d, lang):
    if lang == 'zh':
        story, q = d['故事'], d['问题']; opts = [d['选项' + c] for c in LET]
    else:
        story, q = d['STORY'], d['QUESTION']; opts = [d['OPTION-' + c] for c in LET]
    g = d['答案\nANSWER'].strip()[:1]
    ab = re.sub(r'\s+', ' ', d['能力\nABILITY']).strip()
    return dict(id=f"{d['_task']}#{d['_line']}", task=d['_task'], ability=ab, story=story, question=q,
                options=[str(o).strip() for o in opts], gold=g, lang=lang, story_id=d['_task'] + '|' + d['STORY'],
                idx=d['序号\nINDEX'])

def _group(d):
    if d['_task'] == 'False Belief Task':
        return 'FBT-loc' if 'Location' in d['能力\nABILITY'] else 'FBT-con'
    return d['_task']

def split_map(raws):
    """按组（FBT 位置 / FBT 内容 / 其余各任务）分层：组内故事排序后 random.Random(18) 洗牌，前一半 dev。
    返回 {task|STORY: dev/val}；中英同题同边。"""
    groups = {}
    for d in raws: groups.setdefault(_group(d), set()).add(d['_task'] + '|' + d['STORY'])
    out = {}
    for g in sorted(groups):
        sids = sorted(groups[g]); random.Random(SEED).shuffle(sids)
        for i, s_ in enumerate(sids): out[s_] = 'dev' if i < len(sids) // 2 else 'val'
    return out

# ---------------- P 切片：False Belief Task ----------------
ZH_LOC = re.compile(r'看到了(?P<seen>.+?)，他们在(?P<c0>[^，]+?)里面发现了(?P<obj>[^，]+)，(?P<lv>[^，]+?)离开了(?P<room>[^，]+)，(?P<mv>[^，]+?)把(?P<obj2>[^，]+?)移动到了(?P<c1>[^。]+)。')
EN_LOC = re.compile(r'they find (?P<obj>.+?) in (?:the |a |an )?(?P<c0>[^,]+?), (?P<lv>[^,]+?) leaves (?:the )?(?P<room>[^,]+), (?P<mv>[^,]+?) moves (?:the )?(?P<obj2>.+?) to (?:the |a |an )?(?P<c1>[^.]+)\.')
ZH_CON = re.compile(r'^(?P<f>[^，]+?)在(?P<room>.+?)找到了(?P<c>[^，]+)，.+?标签是(?P<label>[^，]+)，.+?并且找到(?P<actual>[^，]+)，.+?，.+?，(?P<n>[^，]+?)进入了')
EN_CON = re.compile(r'^(?P<f>.+?) finds an? .+?, the (?:label|tag) on the .+? is (?:an? |the |some )?(?P<label>[^,]+), .+? and finds (?:an? |the |some )?(?P<actual>[^,]+), .+?, (?P<n>[^,]+?) enters ')

def parse_story(it, slice_):
    s = it['story']; lang = it['lang']
    if slice_ == 'loc':
        m = (ZH_LOC if lang == 'zh' else EN_LOC).search(s)
        if not m: return None
        d = m.groupdict()
        return dict(init=d['c0'].strip(), final=d['c1'].strip(), M=norm_name(d['mv']), L=norm_name(d['lv']))
    m = (ZH_CON if lang == 'zh' else EN_CON).search(s)
    if not m: return None
    d = m.groupdict()
    return dict(init=d['label'].strip(), final=d['actual'].strip(), M=norm_name(d['f']), L=norm_name(d['n']))

def qtype(it, slice_, P):
    """只读问句。返回 (qt, chain_roles) ；qt ∈ o0_real,o0_init,a1_M,a1_L,a2_M,a2_L；失败返回 None。"""
    q = it['question']; lang = it['lang']
    def role(nm):
        nm = norm_name(nm)
        if nm == P['M']: return 'M'
        if nm == P['L']: return 'L'
        return None
    if lang == 'zh':
        if slice_ == 'loc':
            if q.startswith('现在'): return 'o0_real', []
            if q.startswith('之前'): return 'o0_init', []
            m = re.search(r'[,，]\s*(?P<a>[^,，]+?)认为(?P<b>[^,，]+?)会在哪里寻找', q)
            if m: ch = [role(m['a']), role(m['b'])]
            else:
                m = re.search(r'[,，]\s*(?P<a>[^,，]+?)会在哪里寻找', q)
                ch = [role(m['a'])] if m else None
        else:
            if re.search(r'里面有什么', q): return 'o0_real', []
            if re.search(r'里面应该有什么', q): return 'o0_init', []
            m = re.search(r'[,，]\s*(?P<a>[^,，]+?)认为(?P<b>[^,，]+?)会期望', q)
            if m: ch = [role(m['a']), role(m['b'])]
            else:
                m = re.search(r'[,，]\s*(?P<a>[^,，]+?)期望', q)
                ch = [role(m['a'])] if m else None
    else:
        if slice_ == 'loc':
            if re.match(r'Where (?:is|are) the .+ now\?', q): return 'o0_real', []
            if re.match(r'Where (?:is|are) the .+ before\?', q): return 'o0_init', []
            m = re.search(r'where does (?P<a>.+?) think (?P<b>.+?) looks? for', q, re.I)
            if m: ch = [role(m['a']), role(m['b'])]
            else:
                m = re.search(r'where does (?P<a>.+?) look for', q, re.I)
                ch = [role(m['a'])] if m else None
        else:
            if re.match(r'What (?:is|are) (?:in|inside) the', q): return 'o0_real', []
            if re.match(r'What (?:should|ought to) be (?:in|inside) the', q): return 'o0_init', []
            m = re.search(r'what does (?P<a>.+?) think (?P<b>.+?) expects?', q, re.I)
            if m: ch = [role(m['a']), role(m['b'])]
            else:
                m = re.search(r'what does (?P<a>.+?) expect', q, re.I)
                ch = [role(m['a'])] if m else None
    if not ch or any(c is None for c in ch): return None
    return f'a{len(ch)}_{ch[0]}', ch

def opt_roles(it, P, slice_):
    """每个选项的角色：init/final/third/out（loc）；init=label/final=actual/out（con）。字符串全等。"""
    s = it['story'] if it['lang'] == 'zh' else it['story'].lower()
    roles = []
    for o in it['options']:
        k = o if it['lang'] == 'zh' else o.lower()
        a = P['init'] if it['lang'] == 'zh' else P['init'].lower()
        b = P['final'] if it['lang'] == 'zh' else P['final'].lower()
        if k == a: roles.append('init')
        elif k == b: roles.append('final')
        elif slice_ == 'loc' and k in s: roles.append('third')
        else: roles.append('out')
    return roles

def build_P(raws, lang):
    items = []
    for d in raws:
        if d['_task'] != 'False Belief Task': continue
        it = to_item(d, lang)
        sl = 'loc' if 'Location' in it['ability'] else 'con'
        P = parse_story(it, sl)
        rec = dict(it, slice=sl, parsed=P, qt=None, chain=None, roles=None)
        if P:
            qc = qtype(it, sl, P)
            if qc:
                rec['qt'], rec['chain'] = qc
                rec['roles'] = opt_roles(it, P, sl)
        items.append(rec)
    return items

def build_S(raws, lang):
    return [to_item(d, lang) for d in raws if d['_task'] != 'False Belief Task']

if __name__ == '__main__':
    import collections
    raws = load_raw(); sm = split_map(raws)
    print('stories', len(sm), collections.Counter(sm.values()))
    for lang in ('zh', 'en'):
        P = build_P(raws, lang)
        bad = [r for r in P if r['qt'] is None]
        print(lang, 'P', len(P), 'parse-fail', len(bad), collections.Counter((r['slice'], r['qt']) for r in P))
        for r in bad[:3]: print('  FAIL', r['id'], r['story'][:80], r['question'])
