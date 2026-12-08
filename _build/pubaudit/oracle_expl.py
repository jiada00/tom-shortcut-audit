"""ExploreToM 地点题 oracle（健全性检查；尽力版，只用公开样本里的故事结构文本，没有生成器）。
语义（我们自己的读法）：在场 = entered 后 left 前；动作（挪动 / 告知）的观察者 = 在场者 + 「While this action was happening, X witnessed this action in secret」点名者
 （紧挨其前一句动作）− 「X got distracted and did not realize what happened」点名者；
 挪动：观察者 a: K1[a]=新容器；观察者两两 K2[a][b]=新容器；
 私下告知 A→B 物体在 C：K1[B]=C，K2[A][B]=C，K2[B][A]=C；公开告知：在场者全体同上两两。
 答案：1 阶 = K1[K]；2 阶 = K2[K][L]。房间题：取该容器已知所在房间。
 """
import re
from rules import RE_MOVE, RE_ENT, RE_LEFT, expl_question
RE_SECRET = re.compile(r'^While this action was happening, (?P<a>[A-Z][a-z]+) witnessed this action in secret')
RE_DISTR = re.compile(r'(?P<a>[A-Z][a-z]+) got distracted and did not realize')
RE_TOLD_P = re.compile(r'^(?P<a>[A-Z][a-z]+) told privately to (?P<b>[A-Z][a-z]+) that (?:the )?(?P<o>.+?) (?:is|are) in the (?P<c>.+)\.$')
RE_TOLD_O = re.compile(r'^(?P<a>[A-Z][a-z]+) told out loud that (?:the )?(?P<o>.+?) (?:is|are) in the (?P<c>.+)\.$')

def oracle_expl(r):
    q = expl_question(r['question'])
    if not q: return None
    kind, K, L, thing = q
    ss = r['story_sentences']
    present, K1, K2, room_of = set(), {}, {}, {}
    # 预扫：每个动作句的额外观察者 / 分心者
    secret, distr = {}, {}
    for i, s in enumerate(ss):
        m = RE_SECRET.match(s)
        if m:
            secret.setdefault(i - 1, set()).add(m.group('a'))
            for d in RE_DISTR.finditer(s): distr.setdefault(i - 1, set()).add(d.group('a'))
        elif RE_DISTR.search(s):
            for d in RE_DISTR.finditer(s): distr.setdefault(i - 1, set()).add(d.group('a'))
    def learn(obs, c):
        for a in obs: K1[a] = c
        for a in obs:
            for b in obs:
                if a != b: K2[(a, b)] = c
    for i, s in enumerate(ss):
        m = RE_ENT.match(s)
        if m: present.add(m.group('a')); continue
        m = RE_LEFT.match(s)
        if m: present.discard(m.group('a')); continue
        m = RE_MOVE.match(s)
        if m:
            c = m.group('c')
            if m.group('r'): room_of[c] = m.group('r')
            obs = (present | {m.group('a')} | secret.get(i, set())) - distr.get(i, set()) | {m.group('a')}
            learn(obs, c); continue
        m = RE_TOLD_P.match(s)
        if m:
            c = m.group('c'); a, b = m.group('a'), m.group('b')
            K1[b] = c; K2[(a, b)] = c; K2[(b, a)] = c; continue
        m = RE_TOLD_O.match(s)
        if m:
            learn((present | {m.group('a')} | secret.get(i, set())) - distr.get(i, set()), m.group('c')); continue
    c = K1.get(K) if L is None else K2.get((K, L))
    if kind == 'container': return c
    return room_of.get(thing) or (list(room_of.values())[0] if room_of else None)
