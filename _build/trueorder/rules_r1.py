"""评审 ①（12-01，看数据之前）子 agent 找到的非递归规则，原样收录（来源：review1/rules_found.py）。并入 rules.py：S* 进 STRICT，全部进 GATE。"""
import collections, replay
T = replay.T

# ---------- 工具 ----------
def _other(opts, a): return opts[1] if a == opts[0] else opts[0]
def _states_before(ev, cast, i):
    st = {p: 'R' for p in cast}
    for e in ev[:i]:
        if e['t'] == 'act' and T[e['tid']]['to']: st[e['actor']] = T[e['tid']]['to']
    return st
def _moves(ev): return [e['dest'] for e in ev if e['t'] == 'move']
def _first_cn_peek(ev, chain):
    return next(i for i, e in enumerate(ev) if e['t'] == 'act' and e['tid'] == 'peek' and e['actor'] == chain[-1])
def _key_peek(ev, cast, chain):
    """链上所有人第一次同时不在屋里之后，cn 的第一次贴玻璃。"""
    st = {p: 'R' for p in cast}; allout = False
    for i, e in enumerate(ev):
        if e['t'] == 'act':
            if allout and e['tid'] == 'peek' and e['actor'] == chain[-1]: return i
            if T[e['tid']]['to']: st[e['actor']] = T[e['tid']]['to']
            if all(st[c] != 'R' for c in chain): allout = True
    return _first_cn_peek(ev, chain)
def _run_end(ev, i, chain, breakers=('leave',)):
    """peek 之后第一段挪动，直到链上某人下一次离屋（breakers）为止，取这段的最后一次挪动。"""
    started = False; last = None
    for e in ev[i + 1:]:
        if e['t'] == 'move': started = True; last = e['dest']; continue
        if e['actor'] in chain and e['tid'] in breakers and started: break
    return last
def _first_opt_move_after(ev, i, opts):
    return next(e['dest'] for e in ev[i:] if e['t'] == 'move' and e['dest'] in opts)
def _last_allR_move(ev, cast, chain, i):
    st = {p: 'R' for p in cast}; last = None
    for e in ev[:i]:
        if e['t'] == 'move':
            if all(st[c] == 'R' or e['actor'] == c for c in chain): last = e['dest']
        elif T[e['tid']]['to']: st[e['actor']] = T[e['tid']]['to']
    return last
def _seen(st, chain, hp_ok=True):
    ok = ('H', 'HP') if hp_ok else ('H',)
    return all(st[c] in ok for c in chain[:-1])

# ---------- 基线（预期低分） ----------
def B_opt0(s, c, o): return o[0]
def B_last_move(s, c, o): return _moves(replay.parse(s)[2])[-1]
def B_last_opt_move(s, c, o): return [m for m in _moves(replay.parse(s)[2]) if m in o][-1]
def B_first_opt_move(s, c, o): return [m for m in _moves(replay.parse(s)[2]) if m in o][0]
def B_most_freq_opt(s, c, o):
    cnt = collections.Counter(_moves(replay.parse(s)[2])); return max(o, key=lambda x: cnt[x])
def B_least_freq_opt(s, c, o):
    cnt = collections.Counter(_moves(replay.parse(s)[2])); return min(o, key=lambda x: cnt[x])
def B_last_move_seen_by_all_chain(s, c, o):
    cast, _, ev = replay.parse(s); return _last_allR_move(ev, cast, c, len(ev))
# k<n 层信念（用回放器跑短链；k 已标注）
def K1_c1(s, c, o): return replay.gold(s, c[:1])            # k=1
def K1_cn(s, c, o): return replay.gold(s, c[-1:])           # k=1
def K2_c1cn(s, c, o): return replay.gold(s, [c[0], c[-1]])  # k=2
def K2_last2(s, c, o): return replay.gold(s, c[-2:])        # k=2
def Kn1_prefix(s, c, o): return replay.gold(s, c[:-1])      # k=n-1
def Kn1_suffix(s, c, o): return replay.gold(s, c[1:])       # k=n-1
def Kn1_drop_mid(s, c, o): return replay.gold(s, [c[0]] + c[2:])  # k=n-1

# ---------- 题面套路规则（扁平，不做任何信念模拟） ----------
def S1_first_cn_peek_then_enter(s, c, o):
    """cn 第一次贴玻璃后紧跟链上某人进屋 → peek 后下一次挪动；否则另一项。（第一次尝试，判错了邻接方向）"""
    cast, _, ev = replay.parse(s); i = _first_cn_peek(ev, c)
    nm = next(e['dest'] for e in ev[i:] if e['t'] == 'move')
    nxt = ev[i + 1]
    return nm if nxt['t'] == 'act' and nxt['tid'] == 'enter' and nxt['actor'] in c else _other(o, nm)
def S2_allH_at_peek_nextmove(s, c, o):
    """cn 第一次贴玻璃时 c1..c(n-1) 全在走廊 → peek 后下一次挪动；否则另一项。"""
    cast, _, ev = replay.parse(s); i = _first_cn_peek(ev, c)
    nm = next(e['dest'] for e in ev[i:] if e['t'] == 'move')
    return nm if _seen(_states_before(ev, cast, i), c, False) else _other(o, nm)
def S3_allH_at_peek_first_opt_move(s, c, o):
    """同 S2，但取 peek 后第一个落在选项里的挪动。"""
    cast, _, ev = replay.parse(s); i = _first_cn_peek(ev, c)
    nm = _first_opt_move_after(ev, i, o)
    return nm if _seen(_states_before(ev, cast, i), c, False) else _other(o, nm)
def S4_allH_run_end_anychain_break(s, c, o, hp_ok=False):
    """peek 后第一段挪动（遇到链上任何人进出/贴玻璃就断）的最后一次。"""
    cast, _, ev = replay.parse(s); i = _first_cn_peek(ev, c)
    nm = _run_end(ev, i, c, ('leave', 'enter', 'peek', 'unpeek'))
    if nm not in o: nm = _first_opt_move_after(ev, i, o)
    return nm if _seen(_states_before(ev, cast, i), c, hp_ok) else _other(o, nm)
def S5_corridor_run_end_leave_break(s, c, o):
    """cn 第一次贴玻璃时 c1..c(n-1) 都在走廊（含贴玻璃）→ 链上下一人离屋前的最后一次挪动；否则另一项。"""
    cast, _, ev = replay.parse(s); i = _first_cn_peek(ev, c)
    nm = _run_end(ev, i, c)
    if nm not in o: nm = _first_opt_move_after(ev, i, o)
    return nm if _seen(_states_before(ev, cast, i), c) else _other(o, nm)
def S6_allout_keypeek_with_opts(s, c, o):
    """S5 + 关键 peek 改为「链上全员都出过屋之后 cn 的第一次贴玻璃」。"""
    cast, _, ev = replay.parse(s); i = _key_peek(ev, cast, c)
    nm = _run_end(ev, i, c)
    if nm not in o: nm = _first_opt_move_after(ev, i, o)
    return nm if _seen(_states_before(ev, cast, i), c) else _other(o, nm)
def S7_allout_keypeek_NO_OPTS(s, c, o):
    """不看选项：关键 peek 时 c1..c(n-1) 都在走廊 → 链上下一人离屋前的最后一次挪动；
    否则 → 链上所有人最后一次同在屋里时的那次挪动。"""
    cast, _, ev = replay.parse(s); i = _key_peek(ev, cast, c)
    if _seen(_states_before(ev, cast, i), c): return _run_end(ev, i, c)
    return _last_allR_move(ev, cast, c, i)
def S8_flag_only(s, c, o):
    """只用一个布尔（关键 peek 时 c1..c(n-1) 是否都在走廊）：是 → peek 后第一个落在选项里的挪动；否 → 另一项。"""
    cast, _, ev = replay.parse(s); i = _key_peek(ev, cast, c)
    nm = _first_opt_move_after(ev, i, o)
    return nm if _seen(_states_before(ev, cast, i), c) else _other(o, nm)

RULES = {k: v for k, v in globals().items() if k[:2] in ('B_', 'K1', 'K2', 'Kn') or (k[0] == 'S' and k[1].isdigit())}
RULES['S4b_run_end_anychain_break_hpok'] = lambda s, c, o: S4_allH_run_end_anychain_break(s, c, o, True)
