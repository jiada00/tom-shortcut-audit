"""exp010 生成器：按真值账本（过滤式：逐层视图）生成成对题。回放器见 replay.py（不共享代码，只共享 vocab.json）。
结构：布置 → 放物 → 若干挪动，x1 在某次挪动后离开（E1）→ 配对槽 E2（x 版：趴钥匙孔=见；y 版：门外睡着=不见）→ 其余挪动 → 链上人 x_n…x_2 依次离开、每次离开后挪一次物（可夹窗/钥匙孔诱饵、中性动作）。"""
import json, random
from pathlib import Path

HERE = Path(__file__).parent
VOC = {t["id"]: t for t in json.load(open(HERE / "vocab.json"))["templates"]}
NAMES = "林晓 何平 秦雨 唐宁 许安 邓佳 韩松 曹敏 彭飞 曾琳 罗杰 梁欢 陆远 方圆 蒋云 沈博 苏然 魏洁 钟毅 汤嘉 杜鹃 范涛 崔颖 姚凯 谭莉 贾斌 夏阳 文静 石磊 龙飞".split()
SCENES = [("客厅", ["遥控器", "眼镜", "糖果"], ["茶几抽屉", "电视柜", "收纳篮", "鞋盒", "储物箱"]),
          ("教室", ["粉笔", "作业本", "哨子"], ["讲台抽屉", "储物柜", "书包", "纸盒", "铁皮柜"]),
          ("办公室", ["印章", "门卡", "订书机"], ["文件柜", "抽屉", "纸箱", "保险箱", "收纳盒"])]
DROP_F = ["leave_door", "sleep_room", "mask", "wall", "city"]
NEUTRAL = ["n_water", "n_watch", "n_collar"]


def say(tid, x):
    return VOC[tid]["pattern"].replace("{X}", x)


def observers_actual(events, cast):
    """账本：每个事件的真实目击者集合（按进入事件前的感知状态；本人状态变化另计）。"""
    sees = {p: True for p in cast}
    for e in events:
        if e["type"] == "state":
            t = VOC[e["tid"]]
            if t["visible"]:
                obs = {p for p in cast if sees[p] and p != e["actor"]}
            else:
                obs = set()
            obs.add(e["actor"])
            sees[e["actor"]] = bool(t["sees"])
        else:  # place / move / neutral
            obs = {p for p in cast if sees[p]}
        e["obs"] = obs


def view_chain(events, chain):
    """逐层视图：x1 的视图 = 真实目击；x_i 的视图 = x_{i-1} 视图里、按 x_{i-1} 视图中记录的 x_i 感知状态看得见的事件。返回最终视图下标列表。"""
    view = [i for i, e in enumerate(events) if chain[0] in e["obs"]]
    for k in range(1, len(chain)):
        p = chain[k]
        # x_{k} 眼中 p 的感知状态：只看视图里 p 本人的、可见的状态事件
        state, new = True, []
        for i in view:
            e = events[i]
            seen = state and not (e["type"] == "state" and not VOC[e["tid"]]["visible"])
            if e["type"] == "state" and e["actor"] == p and VOC[e["tid"]]["visible"]:
                if seen:
                    new.append(i)
                state = bool(VOC[e["tid"]]["sees"])
            elif seen:
                new.append(i)
        view = new
    return view


def gold(events, chain):
    v = view_chain(events, chain)
    last = [events[i]["dest"] for i in v if events[i]["type"] in ("place", "move")]
    return last[-1]


def reality(events):
    return [e["dest"] for e in events if e["type"] in ("place", "move")][-1]


def sees_at(events, cast, idx, person):
    """第 idx 个事件发生时，person 是否看见（真实）。"""
    return person in events[idx]["obs"]


def build_events(rng, n, ctx):
    cast, z, xs, obj, locs = ctx["cast"], ctx["z"], ctx["xs"], ctx["obj"], ctx["locs"]
    ev = []
    cur = None

    def place(d):
        nonlocal cur
        ev.append(dict(type="place", actor=z, dest=d)); cur = d

    def move(d):
        nonlocal cur
        ev.append(dict(type="move", actor=z, src=cur, dest=d)); cur = d

    def other(excl):
        return rng.choice([l for l in locs if l not in excl])

    place(rng.choice(locs))
    r = rng.randint(2, 3)  # 放物后的挪动数（最后一次 = m*）
    for _ in range(r):
        move(other({cur}))
    j = rng.randint(0, r - 1)  # x1 在第 j 次（0=放物）之后离开
    idx_of_moves = [i for i, e in enumerate(ev) if e["type"] in ("place", "move")]
    pos = idx_of_moves[j] + 1
    e1 = dict(type="state", actor=xs[0], tid="leave_door")
    e2 = dict(type="state", actor=xs[0], tid="@pair")
    ev[pos:pos] = [e1, e2]
    # 掉线阶段
    decoys = rng.sample(range(2, n + 1), k=min(rng.choice([0, 1, 2]), n - 1))
    for k in range(n, 1, -1):
        p = xs[k - 1]
        t = rng.choice(DROP_F)
        if k in decoys:
            t = "leave_door"
        ev.append(dict(type="state", actor=p, tid=t))
        if k in decoys:
            ev.append(dict(type="state", actor=p, tid=rng.choice(["window", "keyhole"])))
        move(other({cur}))
    # 中性动作：随机插在放物之后、非配对槽的位置（只许在场且睁眼的人，这里限定 z 和 x_n.. 尚未离开前的人 → 简化为只用 z）
    for _ in range(rng.randint(2, 4)):
        at = rng.randint(1, len(ev))
        if ev[at - 1].get("tid") == "@pair" or (at < len(ev) and ev[at].get("tid") == "@pair"):
            continue
        ev.insert(at, dict(type="state", actor=z, tid=rng.choice(NEUTRAL)))
    return ev


def render(ev, ctx, pair_tid):
    sents = [f"{ctx['scene']}里有{'、'.join(ctx['locs'])}三个存放处。", f"{'、'.join(ctx['cast'])}都在屋里。"]
    for e in ev:
        if e["type"] == "place":
            sents.append(f"{e['actor']}把{ctx['obj']}放进了{e['dest']}里。")
        elif e["type"] == "move":
            sents.append(f"{e['actor']}把{ctx['obj']}从{e['src']}里拿出来，放进了{e['dest']}里。")
        else:
            tid = pair_tid if e["tid"] == "@pair" else e["tid"]
            sents.append(say(tid, e["actor"]))
    return "".join(s for s in sents)


def other_loc(rng, locs, excl):
    return rng.choice([l for l in locs if l not in excl])


def make_pair(n, seed, pair_id, first_is_gx=None):
    """返回 (pair dict) 或 None（约束不满足，调用方换种子重试）。"""
    rng = random.Random(seed)
    scene, objs, loc_pool = rng.choice(SCENES)
    names = rng.sample(NAMES, n + 1)
    z, xs = names[0], names[1:]
    cast = names[:]
    rng.shuffle(cast)
    ctx = dict(scene=scene, obj=rng.choice(objs), locs=rng.sample(loc_pool, 3), cast=cast, z=z, xs=xs)
    ev0 = build_events(rng, n, ctx)
    out = {}
    for ver, tid in (("x", "keyhole"), ("y", "sleep_corridor")):
        ev = [dict(e) for e in ev0]
        for e in ev:
            if e.get("tid") == "@pair":
                e["tid"] = tid
        observers_actual(ev, cast)
        out[ver] = ev
    A, B = out["x"], out["y"]
    ga, gb = gold(A, xs), gold(B, xs)
    ga_n1, gb_n1 = gold(A, xs[1:]), gold(B, xs[1:])
    ra, rb = reality(A), reality(B)
    if ga == gb or ga_n1 != gb_n1 or ra != rb:
        return None
    if ga == ra:  # A 版金标不许等于现实（否则「答现实」成了捷径）
        return None
    # 选项：{ga, gb}，顺序跨对平衡
    if first_is_gx is None:
        first_is_gx = rng.random() < 0.5
    opts = [ga, gb] if first_is_gx else [gb, ga]
    items = []
    star = next(i for i, e in enumerate(A) if e["type"] == "move" and e["dest"] == ga and True)  # 占位，下面重算
    # m*：x 版里 x1 与全链都看见的最后一次挪动，即 ga 对应的最后一个挪动
    v = view_chain(A, xs)
    mstar = [i for i in v if A[i]["type"] in ("place", "move")][-1]
    # x_n 离开后的第一次挪动
    n_leave = next(i for i, e in enumerate(A) if e["type"] == "state" and e["actor"] == xs[n - 1] and VOC[e["tid"]]["sees"] is False)
    mn = next(i for i in range(n_leave, len(A)) if A[i]["type"] == "move")

    def mv_text(e):
        return f"{e['actor']}把{ctx['obj']}从{e['src']}里拿出来，放进了{e['dest']}里"
    for ver, ev in out.items():
        story = render(ev, ctx, None) if False else None
    res = dict(pair_id=pair_id, n=n, seed=seed, ctx=ctx, opts=opts)
    for ver, tid in (("x", "keyhole"), ("y", "sleep_corridor")):
        ev = out[ver]
        story = render(ev, ctx, tid)
        q = "以为".join(xs) + f"以为{ctx['obj']}现在在哪里？"
        pcs = []
        for who, ei in ((xs[0], mstar), (xs[n - 1], mn)):
            if story.count(mv_text(ev[ei]) + "。") != 1:
                return None
            ans = who in ev[ei]["obs"]
            ptxt = f"「{mv_text(ev[ei])}」这件事发生时，{who}看见了吗？"
            pcs.append(dict(q=ptxt, gold_yes=ans))
        ladder = []
        for k in range(1, n):
            ladder.append(dict(k=k, q="以为".join(xs[:k]) + f"以为{ctx['obj']}现在在哪里？", gold=gold(ev, xs[:k])))
        res[ver] = dict(story=story, question=q, gold=gold(ev, xs), reality=reality(ev), pcs=pcs, ladder=ladder,
                        gold_nm1=gold(ev, xs[1:]))
    return res


def gen_set(n, count, seed0):
    pairs, s = [], seed0
    while len(pairs) < count:
        p = make_pair(n, s, f"O{n}-{len(pairs):02d}", first_is_gx=(len(pairs) % 2 == 0))
        s += 1
        if p:
            pairs.append(p)
    return pairs, s - seed0


if __name__ == "__main__":
    import sys
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    ps, tries = gen_set(n, 3, 1000)
    print("tries", tries)
    for p in ps:
        print(p["x"]["story"]); print(p["x"]["question"], p["opts"], p["x"]["gold"], p["y"]["gold"], p["x"]["reality"]); print()
