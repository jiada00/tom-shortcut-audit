"""exp016 规则族（预登记见 docs/experiments/exp016-public-tom-shortcuts/readme.md）。
所有规则只读 story_sentences + question（不读 gold / meta / options 以外的元数据，候选集只用于 ExploreToM 的随机基线）。
每条规则返回一个位置字符串（或 None=弃权，按错算）。
"""
import re

# ---------------- Hi-ToM ----------------
def hitom_parse(r):
    """返回 dict: obj, chain, init, final, moves[(idx, agent, dest)], exits{agent:[(idx, loc_at_exit)]}, T(x)"""
    q = r['question']
    m = re.search(r'the (\w+) (?:really )?is\?|the (\w+) is\?|the (\w+)\?$', q)
    obj = None
    mm = re.search(r'the ([\w]+?)(?: really)?(?: is)?\?$', q)
    if r['order'] == 0:
        mm = re.search(r'Where is the (\w+) really\?', q)
    elif r['order'] == 1:
        mm = re.search(r'think the (\w+) is\?', q)
    else:
        mm = re.search(r'thinks the (\w+) is\?', q)
    obj = mm.group(1) if mm else None
    chain = re.findall(r'\b([A-Z][a-z]+)\b', q)[1:] if r['order'] > 0 else []
    loc, init = None, None
    moves, exits, last_exit_idx = [], {}, {}
    for i, s in enumerate(r['story_sentences']):
        m1 = re.match(rf'^The {obj} is in the (\w+)\.$', s)
        m2 = re.match(rf'^(.+?) moved the {obj} to the (\w+)\.$', s)
        m3 = re.match(r'^(.+?) exited the (\w+)\.$', s)
        if m1:
            loc = m1.group(1)
            if init is None: init = loc
        elif m2:
            loc = m2.group(2); moves.append((i, m2.group(1), loc))
        elif m3:
            exits.setdefault(m3.group(1), []).append((i, loc))
    return dict(obj=obj, chain=chain, init=init, final=loc, moves=moves, exits=exits, n=len(r['story_sentences']))

def _T(p, x):
    e = p['exits'].get(x)
    return e[-1][1] if e else p['final']   # 最后一次离场；从未离场则用故事结尾

def _Tidx(p, x):
    e = p['exits'].get(x)
    return e[-1][0] if e else p['n'] + 1

def H_real(r, p=None): return (p or hitom_parse(r))['final']
def H_init(r, p=None): return (p or hitom_parse(r))['init']
def H_a1(r, p=None):
    p = p or hitom_parse(r); return _T(p, p['chain'][0]) if p['chain'] else p['final']
def H_ak(r, p=None):
    p = p or hitom_parse(r); return _T(p, p['chain'][-1]) if p['chain'] else p['final']
def H_min(r, p=None):
    p = p or hitom_parse(r)
    if not p['chain']: return p['final']
    x = min(p['chain'], key=lambda a: _Tidx(p, a)); return _T(p, x)
def H_max(r, p=None):
    p = p or hitom_parse(r)
    if not p['chain']: return p['final']
    x = max(p['chain'], key=lambda a: _Tidx(p, a)); return _T(p, x)
def H_first_mover(r, p=None):
    p = p or hitom_parse(r)
    for i, a, d in p['moves']:
        if a in p['chain']: return d
    return p['init']

def H_lastclaim(r, p=None):
    """最后一句关于该物体的 claimed / told 句里的位置；无则退回现实。不读 chain 任何一层。"""
    p = p or hitom_parse(r)
    for s in reversed(r['story_sentences']):
        m = re.search(rf'(?:publicly claimed|privately told \w+) that (?:the )?{p["obj"]} is in the (\w+)\.$', s)
        if m: return m.group(1)
    return p['final']
def H_pair(r, p=None):
    """只看链上最后两人，取其中更晚离场者的 T；其余层不读。"""
    p = p or hitom_parse(r)
    if not p['chain']: return p['final']
    x = max(p['chain'][-2:], key=lambda a: _Tidx(p, a)); return _T(p, x)

# 计入击穿判据的规则；H_min/H_max 是「简化正确算法」，只作参照，不计击穿
HITOM_RULES = dict(H_real=H_real, H_init=H_init, H_a1=H_a1, H_ak=H_ak, H_first_mover=H_first_mover,
                   H_lastclaim=H_lastclaim, H_pair=H_pair)
HITOM_REF = dict(H_min=H_min, H_max=H_max)

# ---------------- ExploreToM（地点题）----------------
RE_MOVE = re.compile(r'^(?P<a>[A-Z][a-z]+) moved the (?P<o>.+?) to the (?P<c>.+?)(?:, which is also located in (?:the )?(?P<r>.+?)|, leaving the (?P<old>.+?) in its original location)\.$')
RE_ENT = re.compile(r'^(?P<a>[A-Z][a-z]+) entered (?:the )?(?P<r>.+)\.$')
RE_LEFT = re.compile(r'^(?P<a>[A-Z][a-z]+) left (?:the )?(?P<r>.+)\.$')

def expl_question(q):
    """返回 (kind 'container'|'room', K, L or None, thing)"""
    m = re.match(r'^In which (container|room) will ([A-Z][a-z]+) search for the (.+)\?$', q)
    if m: return m.group(1), m.group(2), None, m.group(3)
    m = re.match(r'^In which (container|room) does ([A-Z][a-z]+) think that ([A-Z][a-z]+) will search for the (.+)\?$', q)
    if m: return m.group(1), m.group(2), m.group(3), m.group(4)
    return None

def expl_parse(r):
    """逐句跟踪：容器位置 cont（物体当前所在容器，None=未知）、room_of{容器:房间}。
    snaps 记录每个 left 句时刻的 (cont, room_of 拷贝)。"""
    cont, room_of, cur_room = None, {}, None
    first_cont = None
    left = {}      # agent -> [(idx, cont, dict(room_of))]
    cands_c, cands_r = [], []
    for i, s in enumerate(r['story_sentences']):
        m = RE_MOVE.match(s)
        if m:
            c = m.group('c'); cont = c
            if m.group('r'): room_of[c] = m.group('r'); cands_r.append(m.group('r'))
            else: room_of.setdefault(c, None)
            cands_c.append(c)
            if first_cont is None: first_cont = (c, dict(room_of))
            continue
        m = RE_ENT.match(s)
        if m: cands_r.append(m.group('r')); continue
        m = RE_LEFT.match(s)
        if m:
            cands_r.append(m.group('r'))
            left.setdefault(m.group('a'), []).append((i, cont, dict(room_of)))
    return dict(final=(cont, dict(room_of)), init=first_cont, left=left, n=len(r['story_sentences']),
                cands_c=list(dict.fromkeys(cands_c)), cands_r=list(dict.fromkeys(cands_r)))

def _emit(kind, thing, state):
    cont, room_of = state
    if kind == 'container': return cont
    return room_of.get(thing) or (list(room_of.values())[0] if room_of else None)

def _Tx(p, x):
    e = p['left'].get(x)
    if e: return (e[-1][1], e[-1][2]), e[-1][0]
    return p['final'], p['n'] + 1

def E_real(r, p):
    k, K, L, th = expl_question(r['question']); return _emit(k, th, p['final'])
def E_init(r, p):
    k, K, L, th = expl_question(r['question']); return _emit(k, th, p['init'] or p['final'])
def E_K(r, p):
    k, K, L, th = expl_question(r['question']); return _emit(k, th, _Tx(p, K)[0])
def E_L(r, p):
    k, K, L, th = expl_question(r['question']); return _emit(k, th, _Tx(p, L or K)[0])
def E_min(r, p):
    k, K, L, th = expl_question(r['question'])
    ags = [K] + ([L] if L else [])
    x = min(ags, key=lambda a: _Tx(p, a)[1]); return _emit(k, th, _Tx(p, x)[0])
RE_TOLD = re.compile(r'^[A-Z][a-z]+ told (?:privately to [A-Z][a-z]+|out loud) that (?:the )?(?P<t>.+?) is in (?:the )?(?P<c>.+?)\.$')
def E_lasttold(r, p):
    """最后一句关于该物的 told 句里的容器；无则退回现实。不读 K/L 任何一层。"""
    k, K, L, th = expl_question(r['question'])
    for s in reversed(r['story_sentences']):
        m = RE_TOLD.match(s)
        if m and m.group('t') == th:
            c = m.group('c')
            if k == 'container': return c
            rm = p['final'][1].get(c)
            return rm or _emit(k, th, p['final'])
    return _emit(k, th, p['final'])
def E_pair(r, p):
    """K 与 L 中更晚离场者的 T（只有两层，且不看更晚/更早之外的信息）。"""
    k, K, L, th = expl_question(r['question'])
    ags = [K] + ([L] if L else [])
    x = max(ags, key=lambda a: _Tx(p, a)[1]); return _emit(k, th, _Tx(p, x)[0])

EXPL_RULES = dict(E_real=E_real, E_init=E_init, E_K=E_K, E_L=E_L, E_lasttold=E_lasttold, E_pair=E_pair)
EXPL_REF = dict(E_min=E_min)

def expl_candidates(r, p):
    k = expl_question(r['question'])[0]
    return p['cands_c'] if k == 'container' else p['cands_r']
