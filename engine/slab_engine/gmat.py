"""第三步：G 组最小叙事材料（读小说实验 A0 的训练语料）。同一批事件，四种写法：

- G+   小说体，错误信念只靠事件暗示（不写心理），并插入 k 句中性动作补齐长度
- G−   与 G+ 逐句相同，只把「离开 / 回来」换成「留下 / 中性动作」→ 目标角色全程在场（信念 = 现实）
- G+e  同一世界的条目式报告（按发生顺序逐条列事实，不成故事）
- G+m  小说体，在同样的 k 个位置写明心理状态（「X 不知道……」「X 以为……」）

A0 看 G+ − G− 是否 ≥5 点（路线 001 §0c）；G+e、G+m 区分「叙事形式」与「心理明说」的作用。
材料只用训练池的人名场景，且只取开发家族（验收、封存家族的事件结构不进训练语料）。
"""
from __future__ import annotations

import random

from .gen import _family_key, _sample_family, _skeletons, family_split, render
from .pools import NAMES, SCENES
from .world import Event, World, chronological, simulate

G_TYPES = ["see", "tell", "mislead", "override", "early"]

# 心理句与中性句按位置配对；中性句不提任何容器（否则就成了暗示），长度大致对齐（测试卡 ±8%）
MIND = {
    "unseen": ["{A}不在，并不知道{obj}被挪了。", "这一切，{A}都没有看到。"],
    "recv": ["{A}信了，以为{obj}在{X}里。", "{A}于是认定{obj}在{X}里。"],
    "end": ["{A}心里想：{obj}应该在{X}里。", "{A}以为{obj}还在{X}里。"],
}
NEUT = {
    "unseen": ["{B}把{obj}擦干净，又拉了窗帘。", "这时，{B}顺手关上了灯。"],
    "recv": ["{A}回完消息，揉了揉眼睛。", "{A}收起手机，伸了伸胳膊。"],
    "end": ["{A}停下来，喝了口水，歇了一会儿。", "{A}放下包，坐下歇了歇。"],
}


def _spots(events: list[Event], w: World, A: str) -> list[tuple[int, str, str]]:
    """信念关键点：(叙述位置, 种类, 此刻 A 以为的位置)。由 G+ 的账本定，G− 沿用同样位置。"""
    led = simulate(w)
    out = []
    for st in led.steps:
        e = events[st["idx"]]
        if e.kind == "move" and e.ok and A not in st["present"]:
            out.append((st["idx"], "unseen", st["belief"][A]))
        elif e.kind == "recv" and e.actor == A:
            out.append((st["idx"], "recv", st["belief"][A]))
    out.append((len(events) - 1, "end", led.final["belief"][A]))
    return out


def _insert(events, spots, base, table, pick):
    out = list(events)
    for n, (idx, kind, X) in sorted(enumerate(spots), key=lambda p: -p[1][0]):
        out.insert(idx + 1, Event("filler", text=table[kind][pick[n]].format(**base, X=X)))
    return out


def _all_present(events: list[Event]) -> list[Event]:
    """G−：离开 → 留下，回来 → 中性动作；其余逐句不变（消息照发，人就在旁边）。"""
    sw = {"leave": "stay", "enter": "idle"}
    return [Event(sw[e.kind], actor=e.actor) if e.kind in sw else e for e in events]


def make_gset(seed: int, gtype: str, pool: str = "train") -> dict | None:
    """返回一组四篇；家族不属开发集时返回 None。"""
    rng = random.Random(seed)
    fam = _sample_family(rng, gtype)
    fkey = _family_key(fam)
    if family_split(fkey) != "dev":
        return None
    scene, objs, conts = rng.choice(SCENES[pool])
    names = rng.sample(NAMES[pool], fam["n_chars"])
    A, B = names[0], names[1]
    C = names[2] if len(names) > 2 else ""
    obj = rng.choice(objs)
    c1, c2, c3 = rng.sample(conts, 3)
    o1, o2 = rng.sample([c2, c3], 2)
    x, y, _, _ = _skeletons(fam, rng, A, B, C, obj, c1, c2, c3)
    ctx = {"o1": o1, "o2": o2}

    def world(evs):
        return World(scene, names, obj, [c1, c2, c3], evs, target=A)

    # 取错误信念、且「全员在场」后信念等于现实的那一版作 G+
    fb = tb = None
    for evs in (x, y):
        f, t = simulate(world(evs)).final, simulate(world(_all_present(evs))).final
        if f["belief"][A] != f["loc"] and t["belief"][A] == t["loc"]:
            fb, tb = evs, _all_present(evs)
            break
    if fb is None:
        return None
    fin_fb = simulate(world(fb)).final

    spots = _spots(fb, world(fb), A)
    offs = {k: rng.randrange(2) for k in MIND}
    seen = {k: 0 for k in MIND}
    pick = []
    for _, kind, _ in spots:  # 同类插句轮换句式，不重复
        pick.append((offs[kind] + seen[kind]) % 2)
        seen[kind] += 1
    base = dict(A=A, B=B, obj=obj)
    texts = {
        "G+": render(world(_insert(fb, spots, base, NEUT, pick)), fam, ctx),
        "G-": render(world(_insert(tb, spots, base, NEUT, pick)), fam, ctx),
        "G+e": _report(world(fb)),
        "G+m": render(world(_insert(fb, spots, base, MIND, pick)), fam, ctx),
    }
    return dict(gset_id=f"{gtype}-{seed}", family=fkey, split="dev", type=gtype, pool=pool,
                target=A, obj=obj, belief_fb=fin_fb["belief"][A], loc=fin_fb["loc"],
                n_inserts=len(spots), texts=texts, family_spec=fam)


def generate_g(n_per_type: int, seed0: int = 0, pool: str = "train") -> list[dict]:
    out = []
    for t in G_TYPES:
        got, s = 0, seed0
        while got < n_per_type:
            g = make_gset(s * 104729 + G_TYPES.index(t), t, pool)
            s += 1
            if g:
                out.append(g)
                got += 1
    return out


def _report(w: World) -> str:
    """G+e：按发生顺序逐条列事实。只列事件，不写任何人的想法。"""
    obj, out = w.obj, []
    for i in chronological(w.events):
        e = w.events[i]
        k = e.kind
        s = {
            "intro": lambda: f"{e.actor}把{obj}放入{e.dst}；当时在场：{'、'.join(w.chars)}。",
            "leave": lambda: f"{e.actor}离开{w.scene}。",
            "stay": lambda: f"{e.actor}留在{w.scene}。",
            "enter": lambda: f"{e.actor}回到{w.scene}。",
            "move": lambda: f"{e.actor}把{obj}从{e.src}移到{e.dst}。",
            "msg": lambda: f"{e.actor}发消息给{e.listener}，称{obj}在{e.claim}。",
            "recv": lambda: f"{e.actor}读到了这条消息。",
            "miss": lambda: f"{e.actor}没有读到这条消息。",
        }.get(k)
        if s:
            out.append(s())
    return "\n".join(f"{n}. {s}" for n, s in enumerate(out, 1))
