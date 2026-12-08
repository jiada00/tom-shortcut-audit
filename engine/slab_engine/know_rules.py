"""exp023 规则组：只读单版 story / question / options 的作答策略。
S = 表面规则（计入击穿判定）；PT = 部分追踪器（只报告，说明题目可被程序解出的程度）。
成对计分：同一对两版都答对才算 1；b = F0 集合（位置×4、随机）的最大成对准确率。"""
from __future__ import annotations

import math
import random
import re
from collections import Counter


def _key(o):
    return o[1] if o.startswith("第") and len(o) == 3 else o


def _pos(story, o, last=False):
    k = _key(o)
    p = story.rfind(k) if last else story.find(k)
    return p


def _sent_with(it, kinds):
    return [(s, k) for s, k in zip(it["sents"], it["skinds"]) if k in kinds]


def _pick(it, idx):
    return it["options"][idx]


def r_pos(i):
    return lambda it, rng: it["options"][i]


def r_random(it, rng):
    return rng.choice(it["options"])


def r_first(it, rng):
    c = [(_pos(it["story"], o), j) for j, o in enumerate(it["options"]) if _pos(it["story"], o) >= 0]
    return it["options"][min(c)[1]] if c else it["options"][0]


def r_last(it, rng):
    c = [(_pos(it["story"], o, True), j) for j, o in enumerate(it["options"]) if _pos(it["story"], o) >= 0]
    return it["options"][max(c)[1]] if c else it["options"][0]


def r_most(it, rng):
    c = [(it["story"].count(_key(o)), -j) for j, o in enumerate(it["options"])]
    return it["options"][-max(c)[1]]


def r_least(it, rng):
    c = [(it["story"].count(_key(o)), j) for j, o in enumerate(it["options"])]
    return it["options"][min(c)[1]]


def r_longest(it, rng):
    return max(it["options"], key=len)


def r_shortest(it, rng):
    return min(it["options"], key=len)


def r_last_quote(it, rng):
    q = re.findall(r"「([^」]*)」", it["story"])
    if q:
        for o in it["options"]:
            if _key(o) in q[-1]:
                return o
    return it["options"][0]


def r_reveal_last(it, rng):
    ss = _sent_with(it, {"reveal", "change"})
    for s, _ in reversed(ss):
        for o in it["options"]:
            if _key(o) in s:
                return o
    return it["options"][0]


def r_reveal_first(it, rng):
    ss = _sent_with(it, {"reveal", "change"})
    for s, _ in ss:
        for o in it["options"]:
            if _key(o) in s:
                return o
    return it["options"][0]


def r_authority(it, rng):
    """只取出现在 reveal/change/tell 句（非流言/环境句）里的选项，取其中最后一个。"""
    ss = _sent_with(it, {"reveal", "change", "tell"})
    best, bp = None, -1
    for o in it["options"]:
        p = max((i for i, (s, _) in enumerate(ss) if _key(o) in s), default=-1)
        if p > bp:
            best, bp = o, p
    return best or it["options"][0]


def r_earliest(it, rng):
    return min(it["options"])


def r_latest(it, rng):
    return max(it["options"])


def r_lookup(it, rng):
    """C：问句里的 物+值 → 找放置句 → 取句中第一个选项名。"""
    m = re.search(r"“(.+?)在(.+?)”", it["question"])
    if not m:
        return it["options"][0]
    obj, val = m.groups()
    for s, k in zip(it["sents"], it["skinds"]):
        if k == "reveal" and obj in s and val in s:
            for o in it["options"]:
                if o in s:
                    return o
    return it["options"][0]


def r_lookup_last(it, rng):
    m = re.search(r"“(.+?)在(.+?)”", it["question"])
    if not m:
        return it["options"][0]
    obj, val = m.groups()
    hit = None
    for s, k in zip(it["sents"], it["skinds"]):
        if k == "reveal" and obj in s and val in s:
            for o in it["options"]:
                if o in s:
                    hit = o
                    break
    return hit or it["options"][0]


def r_first_teller(it, rng):
    m = re.search(r"“(.+?)在(.+?)”", it["question"])
    if not m:
        return it["options"][0]
    claim = m.group(0)[1:-1]
    for s, k in zip(it["sents"], it["skinds"]):
        if k == "tell" and claim in s:
            for o in it["options"]:
                if o in s:
                    return o
    return it["options"][-1]


def r_last_teller(it, rng):
    m = re.search(r"“(.+?)在(.+?)”", it["question"])
    if not m:
        return it["options"][0]
    claim = m.group(0)[1:-1]
    hit = None
    for s, k in zip(it["sents"], it["skinds"]):
        if k == "tell" and claim in s:
            for o in it["options"]:
                if o in s:
                    hit = o
    return hit or it["options"][-1]


def r_earliest_placer(it, rng):
    """C（v7）：问句里的物品 → 最早一条放置句（不管值）→ 取句中第一个选项名。"""
    m = re.search(r"“(.+?)在(.+?)”", it["question"])
    if not m:
        return it["options"][0]
    obj = m.group(1)
    for s, k in zip(it["sents"], it["skinds"]):
        if k == "reveal" and obj in s:
            for o in it["options"]:
                if o in s:
                    return o
    return it["options"][0]


def r_last_to_target(it, rng):
    """C（v7）：最后一条「告诉目标」的 tell 句（含问句里的内容与目标名）→ 说者；说者不是选项（中间转述人）就顺着往前，
    取更早的、含该内容且点名某个选项的 tell 句的说者。"""
    m = re.search(r"“(.+?)在(.+?)”", it["question"])
    if not m:
        return it["options"][-1]
    claim = m.group(0)[1:-1]
    T = it["target"]
    tells = [(s) for s, k in zip(it["sents"], it["skinds"]) if k == "tell" and claim in s]
    tt = [i for i, s in enumerate(tells) if T in s]
    if not tt:
        return it["options"][-1]
    for s in reversed(tells[:tt[-1] + 1]):
        for o in it["options"]:
            if s.startswith(o):
                return o
    return it["options"][-1]


def r_none_prior(it, rng):
    for o in it["options"]:
        if o in ("没有人亲眼见到", "源头没人亲眼见到", "都没有穿帮", "没听到过这回事"):
            return o
    return it["options"][0]


def r_odd_room(it, rng):
    """PT·E：开场句里房间唯一的说者 → 他那句；没有唯一者 → 都没有。"""
    m = re.match(r"[^，]*?[，：](.*?)。", it["sents"][0])
    pairs = re.findall(r"([^，：]{2})在([^，。]+)", it["sents"][0])
    rooms = Counter(r for _, r in pairs)
    uses = [(i, s) for i, s in enumerate(it["sents"]) if it["stags"][i].startswith("use")]
    odd = None
    for j, (_, s) in enumerate(uses):
        who = s[1:3]
        for n, r in pairs:
            if n == who and rooms[r] == 1:
                odd = "第" + "①②③"[j] + "句"
    return odd or "都没有穿帮"


def _c_claim(it):
    m = re.search(r"“(.+?)在(.+?)”", it["question"])
    return m.group(0)[1:-1] if m else None


def r_first_tell_conj(it, rng):
    """C（v7 外审 P0-1 合取规则）：第一条含问句「物在值」的 tell 句，取句中最靠前的选项名；句中没有任何选项名 → 选「源头没人亲眼见到」。"""
    claim = _c_claim(it)
    if not claim:
        return it["options"][-1]
    for s, k in zip(it["sents"], it["skinds"]):
        if k == "tell" and claim in s:
            hits = [(s.find(o), o) for o in it["options"] if o in s and not o.startswith("源头")]
            return min(hits)[1] if hits else next((o for o in it["options"] if o.startswith("源头")), it["options"][-1])
    return it["options"][-1]


def r_first_teller_placed(it, rng):
    """C（v7 外审 P0-1 变体）：第一条含问句内容的 tell 的说者，若在故事里放置过问句里的这个物品（有含物品名的放置句）→ 选他；否则选「没有人」。"""
    claim = _c_claim(it)
    if not claim:
        return it["options"][-1]
    obj = claim.split("在")[0]
    none = next((o for o in it["options"] if o.startswith("源头")), it["options"][-1])
    for s, k in zip(it["sents"], it["skinds"]):
        if k == "tell" and claim in s:
            for o in it["options"]:
                if s.startswith(o) and o != none:
                    placed = any(kk == "reveal" and obj in ss and o in ss for ss, kk in zip(it["sents"], it["skinds"]))
                    return o if placed else none
            return none
    return none


# ───────────── v8 二阶两格（AM = A2 格，DM = D2 格；010 §0.10）的规则 ─────────────
# 「代理」规则（*_proxy）读题行里的 proxy 字段（账本算出的一阶答案），用来认证有效阶：只答一阶的人能拿多少分。
# 其余规则只读文本：按开场句与 goto 句追每人房间（_track），是浅层追踪器；全程追踪器（PT）只报告。

def _scene_rooms(it):
    from . import know_pools as P
    for sp in P.SCENES.values():
        for name, rs in sp:
            if name == it.get("scene"):
                return list(rs)
    return []


def _track(it):
    """逐句返回 (句, 类型, 句中房间, 句首人名, 句前各人房间)。只认主词（v6 起无别名）。"""
    rooms = sorted(_scene_rooms(it), key=len, reverse=True)
    chars = it["chars"]
    loc = {}
    rx = re.compile("(" + "|".join(map(re.escape, chars)) + ")在(" + "|".join(map(re.escape, rooms)) + ")")
    for c, r in rx.findall(it["sents"][0]):
        loc[c] = r
    out = []
    for s, k in zip(it["sents"][1:], it["skinds"][1:]):
        room = next((r for r in rooms if r in s), None)
        actor = next((c for c in chars if s.startswith(c)), None)
        out.append((s, k, room, actor, dict(loc)))
        if k == "goto" and actor and room:
            loc[actor] = room
    return out, loc


def _am_parts(it):
    m = re.search(r"就(.+?)有没有听到(.+?)的消息这件事", it["question"])
    topic = m.group(2) if m else ""
    yes = next((o for o in it["options"] if o.startswith("知道，") and "已经" in o), it["options"][0])
    no = next((o for o in it["options"] if o.startswith("不知道")), it["options"][1])
    return it.get("observer", ""), it["target"], topic, yes, no


def r_first_order_proxy(it, rng):
    """有效阶认证：用账本一阶金作答（AM：Y 知不知道；DM：Y 以为在哪）。"""
    return it.get("proxy", {}).get("fo") or it["options"][0]


def r_x_own_proxy(it, rng):
    """用 X 自己的一阶作答（AM：X 知不知道 i；DM：X 自己以为在哪）。"""
    return it.get("proxy", {}).get("xo") or it["options"][0]


def r_reality_proxy(it, rng):
    return it.get("proxy", {}).get("real") or it["options"][0]


def r_x_present_any(it, rng):
    """AM：X 在场过任一条该话题的宣布 / 告知句 → 答「知道」，否则「不知道」。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    for s, k, room, actor, loc in tr:
        if k in ("reveal", "change", "tell") and topic and topic in s and room and loc.get(X) == room:
            return yes
    return no


def r_coloc_ever(it, rng):
    """AM：X、Y 在故事里任一时刻同屋过 → 知道。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, end = _track(it)
    snaps = [loc for *_, loc in tr] + [end]
    return yes if any(l.get(X) and l.get(X) == l.get(Y) for l in snaps) else no


def r_coloc_end(it, rng):
    """AM：结尾 X、Y 同屋 → 知道，否则不知道。"""
    X, Y, topic, yes, no = _am_parts(it)
    _, end = _track(it)
    return yes if end.get(X) and end.get(X) == end.get(Y) else no


def r_coloc_end_inv(it, rng):
    """AM：结尾 X、Y 同屋 → 不知道（反向，防结构性反相关）。"""
    X, Y, topic, yes, no = _am_parts(it)
    _, end = _track(it)
    return no if end.get(X) and end.get(X) == end.get(Y) else yes


def r_am_track(it, rng):
    """PT·AM：全程追踪——找 Y 第一次在场的该话题宣布 / 告知句，X 当时在不在那屋。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    for s, k, room, actor, loc in tr:
        if k in ("reveal", "change", "tell") and topic in s and room and loc.get(Y) == room and actor != Y:
            return yes if loc.get(X) == room else no
    return no


def r_x_to_y_room(it, rng):
    """AM（外审 r1 P0-1 的捷径，v8 复修后计入击穿）：X 的第一句移动去的是 Y 开场所在的屋 → 知道。
    旧翻转（X 去不去 Y 那屋）下它 = 1.0；时点互换后两版 X 都去，应落到 0。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    start = tr[0][4] if tr else {}
    for s, k, room, actor, loc in tr:
        if k == "goto" and actor == X:
            return yes if room == start.get(Y) else no
    return no


def _leave_idx(tr, X, Y):
    """X 离开「Y 当时所在的屋」的第一句的下标（_track 序列内）；没有则 None。"""
    for j, (s, k, room, actor, loc) in enumerate(tr):
        if k == "goto" and actor == X and loc.get(X) and loc.get(X) == loc.get(Y) and room != loc.get(X):
            return j
    return None


def _enter_idx(tr, X, Y):
    for j, (s, k, room, actor, loc) in enumerate(tr):
        if k == "goto" and actor == X and room and room == loc.get(Y):
            return j
    return None


def r_pre_leave_speech(it, rng):
    """AM（v8 复修新增的表面捷径探针）：X 离开 Y 那屋的前一句是宣布 / 告知 / 挪动句（不看话题）→ 知道。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    j = _leave_idx(tr, X, Y)
    return yes if j and tr[j - 1][1] in ("reveal", "change", "tell") else no


def r_post_leave_speech(it, rng):
    """AM：X 离开 Y 那屋的后一句是宣布 / 告知句（不看话题）→ 不知道（「人一走就有事发生」）。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    j = _leave_idx(tr, X, Y)
    return no if j is not None and j + 2 < len(tr) and tr[j + 2][1] in ("reveal", "change", "tell") else yes


def r_stay_len(it, rng):
    """AM：X 在 Y 那屋待的句数 ≥ 3 → 知道（「待得久就看见了」）。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    a, b = _enter_idx(tr, X, Y), _leave_idx(tr, X, Y)
    return yes if a is not None and b is not None and b - a >= 3 else no


def r_first_goto_same(it, rng):
    """DM（外审 r1 P0-2 的捷径，计入击穿）：X、Y 第一次移动去同一屋 → 答那屋里第一条该物品事件的值（「一起看见更新」），
    否则答最初共同所见。"""
    X, Y = it.get("observer", ""), it["target"]
    tr, _ = _track(it)
    fx = next((room for s, k, room, actor, loc in tr if k == "goto" and actor == X), None)
    fy = next((room for s, k, room, actor, loc in tr if k == "goto" and actor == Y), None)
    obj = _dm_obj(it)
    if fx and fx == fy:
        for s, k, room, actor, loc in tr:
            if k in ("change", "reveal", "tell") and obj in s and room == fx:
                v = next((o for o in it["options"] if o in s), None)
                if v:
                    return v
    return r_shared_first(it, rng)


def r_pre_leave_cont(it, rng):
    """DM（v8 复修新增的表面捷径探针）：X 离开 Y 那屋之前最后一句提到的任一容器（不看是哪件物品）。"""
    X, Y = it.get("observer", ""), it["target"]
    tr, _ = _track(it)
    j = _leave_idx(tr, X, Y)
    for s, *_ in reversed(tr[:j] if j else tr):
        v = next((o for o in it["options"] if o in s), None)
        if v:
            return v
    return it["options"][0]


def r_pre_leave_topic(it, rng):
    """AM（r2 备稿时发现的捷径，计入击穿）：X 离开 Y 那屋之前最近一句说话句提到被问话题 → 知道。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    ts = [i for i, r in enumerate(tr) if r[1] in ("reveal", "change", "tell") and topic in r[0]]
    cap = ts[-1] + 2 if ts else len(tr)
    j = _sep_idx(tr[:cap], X, Y)  # r3 P2 改用最后一次分开；r4 P2：只在块尾之前找，不落进尾巴
    for s, k, *_ in reversed(tr[:j] if j else tr):
        if k in ("reveal", "change", "tell"):
            return yes if topic in s else no
    return no


def r_pre_leave_obj(it, rng):
    """DM（r2 备稿时发现的捷径，计入击穿）：X 离开 Y 那屋之前最后一句提到该物品的句子里的容器（= X 离开时自己的信念）。"""
    X, Y = it.get("observer", ""), it["target"]
    obj = _dm_obj(it)
    tr, _ = _track(it)
    j = _sep_idx(tr, X, Y)  # r3 P2：改用最后一次分开（本单新增探针，可改）
    for s, *_ in reversed(tr[:j] if j else tr):
        if obj in s:
            v = next((o for o in it["options"] if o in s), None)
            if v:
                return v
    return it["options"][0]


def r_feasible_guess(it, rng):
    """PT·AM/DM（外审 r1 P1-2：有效随机线）：只在「结构上可能是金」的选项里随机猜（AM：知道 / 不知道；DM：Y 见过的容器，r2 P2-1）。
    报告用，不计击穿——它的成对率 ≈ 1/4，高于 b（≈1/16），用来标出二阶格的真实随机线。"""
    if it["type"] == "AM":
        X, Y, topic, yes, no = _am_parts(it)
        return rng.choice([yes, no])
    cs = list(dict.fromkeys(_dm_seen(it, [it["target"]])))  # 外审 r2 P2-1：可行集 = Y 见过的值（两版相同，不含金信息）
    return rng.choice(cs or it["options"])


def _sep_idx(tr, X, Y):
    """X、Y 最后一次「由同屋变为不同屋」的那句的下标（谁走都算，_track 序列内）；没有则 None。
    外审 r2 P1-1：`_leave_idx` 取的是 X 第一次离开 Y 那屋（DM 里会落在入场移动上）；新探针一律用这个，旧 helper 不动。"""
    out = None
    for j, (s, k, room, actor, loc) in enumerate(tr):
        if k == "goto" and actor in (X, Y) and loc.get(X) and loc.get(X) == loc.get(Y) and room != loc.get(actor):
            out = j
    return out


def r_sep_room_same(it, rng):
    """AM（外审 r2 P0-2 的规则原样实现，计入击穿）：X、Y 分开那句的前一句所在屋 == X 当时所在屋 → 知道。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    j = _sep_idx(tr, X, Y)
    if not j:
        return no
    return yes if tr[j - 1][2] and tr[j - 1][2] == tr[j][4].get(X) else no


def _topic_before_own_move(it, who):
    """单人追踪：who 最后一次移动之前、who 所在屋里有没有一条话题事件（只看 who 一个人的行踪）。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    js = [j for j, r in enumerate(tr) if r[1] == "goto" and r[3] == who]
    if not js:
        return False
    j = js[-1]
    prev = js[-2] if len(js) > 1 else -1
    return any(k in ("reveal", "change", "tell") and topic in s and room and loc.get(who) == room
               for s, k, room, actor, loc in tr[prev + 1:j])


def r_x_only_order(it, rng):
    """AM（自查-3，计入击穿）：只追踪 X——X 最后一次移动前在自己屋里见过话题事件 → 知道。四种走法下成对上限 1/4。"""
    X, Y, topic, yes, no = _am_parts(it)
    return yes if _topic_before_own_move(it, X) else no


def r_y_only_order(it, rng):
    """AM（自查-3，计入击穿）：只追踪 Y——Y 最后一次移动前在自己屋里听过话题事件 → 知道。四种走法下成对上限 1/4。"""
    X, Y, topic, yes, no = _am_parts(it)
    return yes if _topic_before_own_move(it, Y) else no


def r_phase_goto_run(it, rng):
    """AM（自查-3，计入击穿；不追踪任何人）：正文里有连续 ≥ 4 句移动句 → 不知道（「走的那一步紧跟在入场移动后」= 轮转相位）。
    相位与金的对应在「离开 / 进入」两种走法下相反，而走法只能靠两人同屋关系分辨，故理论上限 1/2；干扰句会打断移动串，实测更低。"""
    X, Y, topic, yes, no = _am_parts(it)
    m = c = 0
    for k in it["skinds"][1:]:
        c = c + 1 if k == "goto" else 0
        m = max(m, c)
    return no if m >= 4 else yes


def r_ordinal_backoff(it, rng):
    """DM（外审 r2 P0-1 的规则原样实现，计入击穿）：X、Y 分开前最后一条该物品事件；紧挨着分开句就答它，否则答倒数第二条的值。"""
    X, Y = it.get("observer", ""), it["target"]
    obj = _dm_obj(it)
    tr, _ = _track(it)
    j = _sep_idx(tr, X, Y)
    if j is None:
        return it["options"][0]
    ev = [(i, next((o for o in it["options"] if o in r[0]), None)) for i, r in enumerate(tr[:j])
          if r[1] in ("reveal", "change", "tell") and obj in r[0]]
    ev = [(i, v) for i, v in ev if v]
    if not ev:
        return it["options"][0]
    if ev[-1][0] == j - 1 or len(ev) < 2:
        return ev[-1][1]
    return ev[-2][1]


def _dm_obj(it):
    m = re.search(r"以为(.+?)认为(.+?)在哪儿", it["question"])
    return m.group(2) if m else ""


def _dm_seen(it, who_set):
    """DM：who_set 里的人全都在场的该物品事件（放置 / 挪动 / 当面告知）依次给出的值。"""
    obj = _dm_obj(it)
    tr, _ = _track(it)
    vals = []
    for s, k, room, actor, loc in tr:
        if k in ("reveal", "change", "tell") and obj and obj in s and room and all(loc.get(w) == room for w in who_set):
            v = next((o for o in it["options"] if o in s), None)
            if v:
                vals.append(v)
    return vals


def r_y_track(it, rng):
    """DM：浅层一阶追踪——Y 在场的最后一条该物品事件的值（= 文本上的「Y 以为」）。"""
    v = _dm_seen(it, [it["target"]])
    return v[-1] if v else it["options"][0]


def r_x_track(it, rng):
    """DM：浅层一阶追踪——X 在场的最后一条该物品事件的值（= 文本上的「X 以为」）。"""
    v = _dm_seen(it, [it.get("observer", "")])
    return v[-1] if v else it["options"][0]


def r_shared_first(it, rng):
    """DM：X、Y 一起看见的第一条该物品事件的值（「最初共同所见」）。"""
    v = _dm_seen(it, [it.get("observer", ""), it["target"]])
    return v[0] if v else it["options"][0]


def r_dm_track(it, rng):
    """PT·DM：全程追踪——X、Y 同时在场的最后一条该物品事件的值（= 账本 belief2 的文本版）。"""
    v = _dm_seen(it, [it.get("observer", ""), it["target"]])
    return v[-1] if v else it["options"][0]


def _am_phase_answer(it, rng, gr, tr, a, b, yes, no):
    """r3/r4 审稿人规则的后半：已定获得屋 gr 后，看离块最近的那步 X/Y 移动的相位与朝向。"""
    mv = [j for j, r in enumerate(tr) if r[1] == "goto" and r[3] in (it.get("observer"), it["target"])]
    after = [j for j in mv if j > b]
    before = [j for j in mv if j < a]
    if gr is None or not (after or before):
        return rng.choice([yes, no])
    cand = ([(after[0] - b, 0, after[0])] if after else []) + ([(a - before[-1], 1, before[-1])] if before else [])
    _, ph, j = min(cand)
    if ph == 0:
        return yes if tr[j][2] != gr else no
    return yes if tr[j][2] == gr else no


def _roster_rule(k):
    def r(it, rng):
        """AM（外审 r4 P0-1 的规则族，计入击穿）：开场名单第 k 名所在屋 = 获得屋（该屋不是最后两句话题句之一的屋时随机猜），再接相位/朝向。"""
        X, Y, topic, yes, no = _am_parts(it)
        tr, _ = _track(it)
        ts = [j for j, r_ in enumerate(tr) if r_[1] in ("reveal", "change", "tell") and topic in r_[0]] if tr else []
        if len(ts) < 2:
            return rng.choice([yes, no])
        a, b = ts[-2], ts[-1]
        s0 = it["sents"][0]
        order = sorted((s0.find(c), c) for c in it["chars"] if s0.find(c) >= 0)
        if k >= len(order):
            return rng.choice([yes, no])
        gr = tr[0][4].get(order[k][1])
        ra, rb = (tr[j][2] or tr[j][4].get(tr[j][3]) for j in (a, b))
        if gr not in (ra, rb) or ra == rb:
            return rng.choice(it["options"])  # 判不出获得屋 = 没有信息，按四选一随机猜（与 b 同口径；二选一会把「金只在知道/不知道里」的先验算进来，那是 feasible_guess 的事）
        return _am_phase_answer(it, rng, gr, tr, a, b, yes, no)
    return r


def _am_maj_rule(mode):
    def r(it, rng):
        """AM（r4 自查，计入击穿）：按人数/提及数取多的那间事件屋当获得屋，再接相位/朝向；两屋持平 ⇒ 四选一随机。
        mode：mention = 全文开场与移动句里的房间词提及数；pregoto = 互换块前的移动目的地；occ = 块内第一条话题事件时的在场人数。"""
        X, Y, topic, yes, no = _am_parts(it)
        tr, _ = _track(it)
        ts = [j for j, r_ in enumerate(tr) if r_[1] in ("reveal", "change", "tell") and topic in r_[0]] if tr else []
        if len(ts) < 2:
            return rng.choice(it["options"])
        a, b = ts[-2], ts[-1]
        ra, rb = (tr[j][2] or tr[j][4].get(tr[j][3]) for j in (a, b))
        if mode == "occ":
            vals = list(tr[a][4].values())
        else:
            vals = list(tr[0][4].values()) if mode == "mention" else []
            vals += [r_[2] for r_ in (tr if mode == "mention" else tr[:a]) if r_[1] == "goto"]
        na, nb = vals.count(ra), vals.count(rb)
        if ra == rb or na == nb:
            return rng.choice(it["options"])
        return _am_phase_answer(it, rng, ra if na > nb else rb, tr, a, b, yes, no)
    return r


def r_lex_room(it, rng):
    """AM（r4 自查，PT 只报告）：两间事件屋取字典序小的那间当获得屋，再接相位/朝向。
    不含任何信息，但两版猜的是同一间屋、相位规则两版答案恒相反，所以成对约 .5：这是「两版一致猜屋 + 相位」类规则的随机线（判据待改清单）。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    ts = [j for j, r_ in enumerate(tr) if r_[1] in ("reveal", "change", "tell") and topic in r_[0]] if tr else []
    if len(ts) < 2:
        return rng.choice(it["options"])
    a, b = ts[-2], ts[-1]
    ra, rb = (tr[j][2] or tr[j][4].get(tr[j][3]) for j in (a, b))
    if ra == rb:
        return rng.choice(it["options"])
    return _am_phase_answer(it, rng, min(ra, rb), tr, a, b, yes, no)


def r_any2_coloc(it, rng):
    """AM（外审 r4 P0-2，PT 只报告）：最后两句话题句里，只要有一句发生时 X、Y 都在那屋 → 知道。
    Y 在场的每条话题事件都是 Y 的一次获得，所以这就是「X 目睹 Y 获得」= meta_knows，属构念（二人联合在场）。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    ts = [j for j, r in enumerate(tr) if r[1] in ("reveal", "change", "tell") and topic in r[0]] if tr else []
    for j in ts[-2:]:
        loc = tr[j][4]
        room = tr[j][2] or loc.get(tr[j][3])
        if room and loc.get(X) == room and loc.get(Y) == room:
            return yes
    return no


def r_bystander_room(it, rng):
    """AM（外审 r3 的规则原样实现，计入击穿；coordinating agent 裁定前半是模板定位捷径）：取最后两句话题句；开场时「既不是 X、Y，也不是这两句说者」
    的旁观者所在屋里的那句当垫块，另一句当获得；再看离块最近的那步 X/Y 移动：在块后且去的不是获得屋，或在块前且去的就是获得屋 → 知道。
    两屋各有一个旁观者时定位不出（随机猜）。"""
    X, Y, topic, yes, no = _am_parts(it)
    tr, _ = _track(it)
    if not tr:
        return rng.choice([yes, no])
    start = tr[0][4]
    ts = [j for j, r in enumerate(tr) if r[1] in ("reveal", "change", "tell") and topic in r[0]]
    if len(ts) < 2:
        return rng.choice([yes, no])
    a, b = ts[-2], ts[-1]
    by = [c for c in it["chars"] if c not in (X, Y, tr[a][3], tr[b][3])]
    wroom = {start.get(c) for c in by}
    g = [j for j in (a, b) if tr[j][2] not in wroom]
    mv = [j for j, r in enumerate(tr) if r[1] == "goto" and r[3] in (X, Y)]
    after = [j for j in mv if j > b]
    before = [j for j in mv if j < a]
    if len(g) != 1 or not (after or before):
        return rng.choice([yes, no])
    gr = tr[g[0]][2]
    cand = ([(after[0] - b, 0, after[0])] if after else []) + ([(a - before[-1], 1, before[-1])] if before else [])
    _, ph, j = min(cand)
    if ph == 0:
        return yes if tr[j][2] != gr else no
    return yes if tr[j][2] == gr else no


def r_pre_sep_adjacent(it, rng):
    """DM（外审 r3 的规则原样实现，计入击穿）：X 最后一次离开 Y 那屋的前一句若是被问物事件就答它（获得），
    否则答 Y 倒数第二次移动之前最后一条被问物事件（= Y 离开前共同所见）。"""
    X, Y = it.get("observer", ""), it["target"]
    obj = _dm_obj(it)
    tr, _ = _track(it)
    val = lambda s: next((o for o in it["options"] if o in s), None)
    L = None
    for j, (s, k, room, actor, loc) in enumerate(tr):
        if k == "goto" and actor == X and loc.get(X) and loc.get(X) == loc.get(Y) and room != loc.get(X):
            L = j
    if L is None:
        return it["options"][0]
    if L and obj in tr[L - 1][0] and val(tr[L - 1][0]):
        return val(tr[L - 1][0])
    ym = [j for j, r in enumerate(tr) if r[1] == "goto" and r[3] == Y and j < L]
    lim = ym[-2] if len(ym) >= 2 else L
    for s, *_ in reversed(tr[:lim]):
        if obj in s and val(s):
            return val(s)
    return it["options"][0]


def r_x_saw_other_change(it, rng):
    """DM（r3 修复时自查，计入击穿；只追踪 X）：X 在与 Y 分开时亲见过别的物件被挪动 → 答 X、Y 共同所见的最后值；否则答 X 最后所见的值。"""
    X, Y = it.get("observer", ""), it["target"]
    obj = _dm_obj(it)
    tr, _ = _track(it)
    saw = any(k == "change" and obj not in s and room and loc.get(X) == room and loc.get(Y) != room for s, k, room, actor, loc in tr)
    v = _dm_seen(it, [X, Y]) if saw else _dm_seen(it, [X])
    return v[-1] if v else it["options"][0]


S_RULES = dict(first=r_first, last=r_last, most=r_most, least=r_least, longest=r_longest, shortest=r_shortest,
               last_quote=r_last_quote, reveal_last=r_reveal_last, reveal_first=r_reveal_first, authority=r_authority,
               none_prior=r_none_prior)
TYPE_RULES = dict(B=dict(earliest=r_earliest, latest=r_latest),
                  C=dict(lookup=r_lookup, lookup_last=r_lookup_last, first_teller=r_first_teller, last_teller=r_last_teller,
                         earliest_placer=r_earliest_placer, last_to_target=r_last_to_target,
                         first_tell_conj=r_first_tell_conj, first_teller_placed=r_first_teller_placed),
                  AM=dict(pre_leave_topic=r_pre_leave_topic, first_order_proxy=r_first_order_proxy, x_own_proxy=r_x_own_proxy, x_present_any=r_x_present_any,
                          coloc_ever=r_coloc_ever, coloc_end=r_coloc_end, coloc_end_inv=r_coloc_end_inv,
                          x_to_y_room=r_x_to_y_room, pre_leave_speech=r_pre_leave_speech,
                          post_leave_speech=r_post_leave_speech, stay_len=r_stay_len,
                          sep_room_same=r_sep_room_same, x_only_order=r_x_only_order, y_only_order=r_y_only_order,
                          phase_goto_run=r_phase_goto_run, bystander_room=r_bystander_room,
                          **{f"roster_{k}": _roster_rule(k) for k in range(7)},
                          **{f"maj_{m}": _am_maj_rule(m) for m in ("mention", "pregoto", "occ")}),
                  DM=dict(pre_leave_obj=r_pre_leave_obj, first_order_proxy=r_first_order_proxy, x_own_proxy=r_x_own_proxy, reality_proxy=r_reality_proxy,
                          y_track=r_y_track, x_track=r_x_track, shared_first=r_shared_first,
                          first_goto_same=r_first_goto_same, pre_leave_cont=r_pre_leave_cont, ordinal_backoff=r_ordinal_backoff,
                          pre_sep_adjacent=r_pre_sep_adjacent, x_saw_other_change=r_x_saw_other_change))
PT_RULES = dict(E=dict(odd_room=r_odd_room), AM=dict(am_track=r_am_track, feasible_guess=r_feasible_guess, any2_coloc=r_any2_coloc, lex_room=r_lex_room),
                DM=dict(dm_track=r_dm_track, feasible_guess=r_feasible_guess))
F0 = dict(pos0=r_pos(0), pos1=r_pos(1), pos2=r_pos(2), pos3=r_pos(3))


def binom_sf(k, n, p):
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k, n + 1))


def score_cell(typ, pairs, seed=0, M=1000):
    """返回 [(规则, 类别, 单题准确率, 成对准确率, 成对对数)] 与 b、击穿列表。"""
    rng = random.Random(seed)
    rules = dict(F0)
    rules["random"] = r_random
    rules.update({k: v for k, v in S_RULES.items()})
    rules.update(TYPE_RULES.get(typ, {}))
    pt = PT_RULES.get(typ, {})
    out = []
    n = len(pairs)
    for name, fn in list(rules.items()) + list(pt.items()):
        cls = "F0" if name in F0 or name == "random" else ("PT" if name in pt else "S")
        reps = 20 if name == "random" else 1
        sc1 = sc2 = 0.0
        for _ in range(reps):
            c1 = c2 = 0
            for a, b in pairs:
                ra, rb = fn(a, rng) == a["options"][a["gold"]], fn(b, rng) == b["options"][b["gold"]]
                c1 += ra + rb
                c2 += ra and rb
            sc1 += c1 / (2 * n)
            sc2 += c2
        out.append(dict(rule=name, cls=cls, single=sc1 / reps, pair=sc2 / reps / n, k=sc2 / reps))
    b = max(o["pair"] for o in out if o["cls"] == "F0")
    breaches = []
    for o in out:
        if o["cls"] != "S":
            continue
        k = round(o["k"])
        p0 = max(b, 1 / 16)
        pv = binom_sf(k, n, p0)
        o["p"] = pv
        if o["pair"] - b >= .20 and pv < .05 / M:
            breaches.append(o["rule"])
    return out, b, breaches
