"""Hi-ToM 正确追踪器 oracle（健全性检查用，不计入击穿）。
语义来自 Hi-ToM 题面前言（4 条假设）+ 对生成器信念更新规则的理解（我们自己重写，不 import 其代码）：
- 在场者（含搬动者）看到的事件：所有「互异人名的有序元组」（长度 1–4）对 obj 的信念 := 新位置；
- 公开声称：听众里比说话者先离场者 = 信的一方；信者 b：(b)=L，(b,S)=L，(S,b)=L；不信者 d：(S,d)=L；其余层不变；
- 私下告知（说 S → 听 b）：b 比 S 先离场则信：(b)=L，(b,S)=L；无论信否 (S,b)=L。
金标 = 链对应元组最终的值。读了全部 claims。
"""
import re
from itertools import permutations
from rules import hitom_parse

REFRESH = True

MOVER_HIGHER = True   # 假设变体：搬动者是否参与 ≥2 阶元组的更新

def _set_all(B, obs, loc, mover=None):
    if mover is not None and not MOVER_HIGHER:
        B[(mover,)] = loc
        obs = [a for a in obs if a != mover]
    for k in range(1, 5):
        for t in permutations(obs, k):
            B[t] = loc

def oracle_hitom(r):
    p = hitom_parse(r); obj = p['obj']; chain = tuple(p['chain'])
    ss = r['story_sentences']
    # 先扫一遍：每人最后离场序号（信任用）
    last_exit = {}
    for i, s in enumerate(ss):
        m = re.match(r'^(.+?) exited the (\w+)\.$', s)
        if m: last_exit[m.group(1)] = i
    B, present, loc = {}, set(), None
    room, obj_room = None, {}   # 进入非 waiting_room 的房间时，进入者得知该房间里所有物体的真实位置（生成器 EnterAction 的行为）
    names = lambda g: [n.strip() for n in re.split(r',| and ', g) if n.strip()]
    for i, s in enumerate(ss):
        m = re.match(r'^(.+) entered the (\w+)\.$', s)
        if m:
            if m.group(2) != 'waiting_room':
                present = set(names(m.group(1))); room = m.group(2)
                if REFRESH and obj_room.get(obj) == room and loc is not None: _set_all(B, sorted(present), loc)
            continue
        m = re.match(r'^(.+?) exited the (\w+)\.$', s)
        if m: present.discard(m.group(1)); continue
        m = re.match(rf'^The {obj} is in the (\w+)\.$', s)
        if m: loc = m.group(1); obj_room[obj] = room; _set_all(B, sorted(present), loc); continue
        m = re.match(rf'^(.+?) moved the {obj} to the (\w+)\.$', s)
        if m: loc = m.group(2); obj_room[obj] = room; _set_all(B, sorted(present | {m.group(1)}), loc, mover=m.group(1)); continue
        m = re.match(rf'^(.+?) publicly claimed that {obj} is in the (\w+)\.$', s)
        if m:
            S, L = m.group(1), m.group(2)
            for b in [a for a in last_exit if a != S and a in last_exit]:
                pass
            listeners = [a for a in last_exit if a != S and last_exit[a] > -1 and _in_final(ss, a)]
            for b in listeners:
                if last_exit[b] < last_exit.get(S, 10**9):
                    B[(b,)] = L; B[(b, S)] = L; B[(S, b)] = L
                else:
                    B[(S, b)] = L
            continue
        m = re.match(rf'^(.+?) privately told (.+?) that the {obj} is in the (\w+)\.$', s)
        if m:
            S, b, L = m.groups()
            if last_exit.get(b, 10**9) < last_exit.get(S, 10**9):
                B[(b,)] = L; B[(b, S)] = L
            B[(S, b)] = L
    if not chain: return loc
    return B.get(chain)

def _in_final(ss, a):
    """a 是否出现在最后一个 waiting_room 进入句的名单里（公开声称的听众）"""
    for s in reversed(ss):
        m = re.match(r'^(.+) entered the waiting_room\.$', s)
        if m: return a in [n.strip() for n in re.split(r',| and ', m.group(1))]
    return False
