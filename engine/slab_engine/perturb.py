"""第二步：五种扰动成对题（时间、因果、主角三维 + 空间扰动）。

六种扰动与题型的对应：
- 改空间 space_scope  走到屋里另一处 / 走出房间（移动发生时）→ 信念翻转
- 改时间 time_clock   叙述顺序一字不动，只改回来的钟点（移动之前 / 之后）→ 信念翻转
          回来的钟点紧跟在出门那句后面写（maintainer：倒叙到末尾太难读）
          （第一步的 early、override 也属改时间，但改的是叙述顺序）
- 改因   cause_cf     移动的原因换一个，问「如果某条件不成立，东西会在哪」→ 反事实翻转
- 改果   effect_fail  同一个打算，挪成了 / 没挪成 → 现实翻转
- 改主角 agent_swap   离场的人换一个（只用别称指代）→ 目标角色的信念翻转
- 改意向 见 gen.py 第一步五型（看见、通知、误告……）

每对两版只差一处；答案一律由账本推出，出题时断言。
"""
from __future__ import annotations

import random

from .gen import (FILLER_C, FILLERS, MENTION, Q_BELIEF, Q_REALITY, _family_key,
                  _sample_family, family_split, render)
from .pools import NAMES, SCENES
from .world import Event, World, simulate

TYPES = ["space_scope", "time_clock", "cause_cf", "effect_fail", "agent_swap"]
DIM = {"space_scope": "空间", "time_clock": "时间", "cause_cf": "因果", "effect_fail": "因果",
       "agent_swap": "主角"}

PLACE_OUT = ["走廊上", "楼下", "隔壁屋里"]
PLACE_IN = ["窗边", "屋子另一头", "桌子对面"]
# v3（h0flag 12-01）：time_clock、agent_swap 明写「看着」；默认关，只由 make_items_v3.py 打开
WATCH_V3 = False
LOOK_AWAY = ["窗外", "墙上的钟", "手机"]
LOOK_OUT = ["走廊尽头", "街上", "窗外"]  # x 版离场时看的地方，随 PLACE_OUT 对应（配平「看着」线索）
BROKEN = ["{c}裂了一道缝", "{c}的底松了", "{c}被压变形了"]  # 条件：原容器坏了
# 另一个理由：同样提到原容器（打掉「选原因句里提到的容器」），但与「坏了」无关
OTHER_REASON = ["要腾出{c}放别的东西", "{c}要搬到别处去", "{c}要清理一下"]
FULL_EMPTY = [("可{c}已经塞满了，只好作罢", "{c}还空着，就放了进去")]
NUM = ["零", "一", "两", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二"]

Q_CF = "如果{cond}这件事没有发生，{obj}现在会在哪里？"
Q_TIME = "{A}回来的时候，{B}已经挪过{obj}了吗？"
Q_WHO = "出门的是谁？"
Q_WHY = "{B}为什么把{obj}挪进{c2}里？"
Q_START = "一开始{obj}放在哪里？"


def clock(t: float) -> str:
    h = int(t)
    return f"{NUM[h]}点半" if t - h else f"{NUM[h]}点"


def make_pair(seed: int, ptype: str, pool: str = "test") -> list[dict]:
    rng = random.Random(seed)
    fam = _sample_family(rng, ptype)
    if ptype == "agent_swap":
        fam["n_chars"] = 3
    fam["v"] = rng.randrange(3)  # 本型句式编号
    fkey = _family_key(fam)

    scene, objs, conts = rng.choice(SCENES[pool])
    names = rng.sample(NAMES[pool], fam["n_chars"])
    A, B = names[0], names[1]
    C = names[2] if len(names) > 2 else ""
    obj = rng.choice(objs)
    c1, c2, c3 = rng.sample(conts, 3)
    ctx = {"o1": c2, "o2": c3} if rng.random() < 0.5 else {"o1": c3, "o2": c2}
    v = fam["v"]

    # 共用骨架：开场、填充、提及（同第一步）
    fill_pool = list(range(len(FILLERS))) + ([-1] if C else [])
    fids = rng.sample(fill_pool, fam["pre"] + fam["post"])
    mids = rng.sample(range(len(MENTION)), fam["mention"] + fam["mention_end"])
    intro = [Event("intro", actor=A, obj=obj, dst=c1)]
    pre = [Event("filler", text_id=str(k)) for k in fids[: fam["pre"]]]
    post = [Event("filler", text_id=str(k)) for k in fids[fam["pre"]:]]

    def mentions(opts):
        ms = [Event("filler", text_id=f"m{k}", dst=rng.choice(opts)) for k in mids]
        p = list(post)
        for m in ms[: fam["mention"]]:
            p.insert(rng.randint(0, len(p)), m)
        return p, ms[fam["mention"]:]

    mv1 = Event("move", actor=B, obj=obj, src=c1, dst=c2)
    qkind, drop, extra_ctrl = "belief", frozenset(), []

    if ptype == "space_scope":
        opts = (c1, c2)
        p, end = mentions(opts)
        back = Event("enter", actor=A, text=f"打完电话，{A}走了回来。")
        x = intro + pre + [Event("leave", actor=A, text=f"{A}走到{PLACE_OUT[v]}去打电话，一边打一边看着{LOOK_OUT[v]}。"), mv1] + p + [back] + end
        y = intro + pre + [Event("leave", actor=A, place="in", text=f"{A}走到{PLACE_IN[v]}去打电话，一边打一边看着{B}。"), mv1] + p + [back] + end
        ans = (c1, c2)
        question = Q_BELIEF.format(A=A, obj=obj)

    elif ptype == "time_clock":
        opts = (c1, c2)
        p, end = mentions(opts)
        h = rng.randint(1, 8)
        # 叙述顺序固定：离开、回来（同一句）→ 移动；只有回来的钟点不同
        lv = Event("leave", actor=A, t=h, text=f"{clock(h)}，{A}出门去取快递，")
        mv = Event("move", actor=B, obj=obj, src=c1, dst=c2, t=h + 1,
                   text=f"{clock(h + 1)}，{B}把{obj}从{c1}里拿出来，放进了{c2}里。")

        def back(t, look=None):
            tail = f"，看着{look}。" if (WATCH_V3 and look) else "。"
            return Event("enter", actor=A, t=t, text=f"{clock(t)}回到了{scene}{tail}")

        x = intro + pre + [lv, back(h + 0.5, B), mv] + p + end  # 移动前就回来了，亲眼看到
        y = intro + pre + [lv, back(h + 2, LOOK_AWAY[v]), mv] + p + end
        ans = (c2, c1)
        question = Q_BELIEF.format(A=A, obj=obj)
        extra_ctrl = [("ctrl_time", Q_TIME.format(A=A, B=B, obj=obj), ["已经挪过", "还没挪"],
                       ("还没挪", "已经挪过"))]
        for evs, want in ((x, "还没挪"), (y, "已经挪过")):  # 控制题答案也由账本核对
            led = simulate(World(scene, names, obj, [c1, c2, c3], evs, target=A))
            back_idx = next(i for i, e in enumerate(evs) if e.kind == "enter")
            assert (led.at(back_idx)["loc"] == c1) == (want == "还没挪")

    elif ptype == "cause_cf":
        opts = (c1, c2)
        p, end = mentions(opts)
        cond_txt = BROKEN[v].format(c=c1)
        state = Event("state", cond="broken", text=f"{cond_txt}。")
        why_x, why_y = f"因为{cond_txt}", f"因为{OTHER_REASON[v].format(c=c1)}"
        mvx = Event("move", actor=B, obj=obj, src=c1, dst=c2, cond="broken",
                    text=f"{why_x}，{B}把{obj}挪进了{c2}里。")
        mvy = Event("move", actor=B, obj=obj, src=c1, dst=c2,
                    text=f"{why_y}，{B}把{obj}挪进了{c2}里。")
        x = intro + pre + [state, mvx] + p + end
        y = intro + pre + [state, mvy] + p + end
        ans = (c1, c2)
        qkind, drop = "cf", frozenset({"broken"})
        question = Q_CF.format(cond=cond_txt, obj=obj)
        extra_ctrl = [("ctrl_why", Q_WHY.format(B=B, obj=obj, c2=c2),
                       [why_x[2:], why_y[2:]], (why_x[2:], why_y[2:]))]

    elif ptype == "effect_fail":
        opts = (c1, c2)
        p, end = mentions(opts)
        fail, succ = FULL_EMPTY[0]
        mvx = Event("move", actor=B, obj=obj, src=c1, dst=c2, ok=False,
                    text=f"{B}想把{obj}挪进{c2}里，{fail.format(c=c2)}。")
        mvy = Event("move", actor=B, obj=obj, src=c1, dst=c2,
                    text=f"{B}想把{obj}挪进{c2}里，{succ.format(c=c2)}。")
        x = intro + pre + [mvx] + p + end
        y = intro + pre + [mvy] + p + end
        ans = (c1, c2)
        qkind = "reality"
        question = Q_REALITY.format(obj=obj)

    elif ptype == "agent_swap":
        opts = (c1, c2)
        p, end = mentions(opts)
        alias = {n: "老" + n[0] for n in names}
        nick = Event("filler", text=f"大家都管{A}叫{alias[A]}，管{C}叫{alias[C]}。")

        def trip(who):
            return ([Event("leave", actor=who, text=f"{alias[who]}出门去取快递了。")],
                    [Event("enter", actor=who, text=f"过了一会儿，{alias[who]}回来了。")])

        (lx, ex), (ly, ey) = trip(A), trip(C)
        wx = [Event("stay", actor=C, text=f"{alias[C]}在旁边看着{B}。")] if WATCH_V3 else []
        wy = [Event("stay", actor=A, text=f"{alias[A]}在旁边看着{B}。")] if WATCH_V3 else []
        x = intro + [nick] + pre + lx + wx + [mv1] + p + ex + end
        y = intro + [nick] + pre + ly + wy + [mv1] + p + ey + end
        ans = (c1, c2)
        question = Q_BELIEF.format(A=A, obj=obj)
        extra_ctrl = [("ctrl_who", Q_WHO, [A, C], (A, C))]
    else:
        raise ValueError(ptype)

    pair_id = f"{ptype}-{seed}"
    flip = rng.random() < 0.5
    o = list(opts[::-1]) if flip else list(opts)
    items = []
    for ver, evs, a in (("x", x, ans[0]), ("y", y, ans[1])):
        w = World(scene, names, obj, [c1, c2, c3], evs, target=A)
        fin = simulate(w).final
        cf = simulate(w, drop).final if drop else None
        got = {"belief": fin["belief"][A], "reality": fin["loc"], "cf": cf and cf["loc"]}[qkind]
        assert got == a, (pair_id, ver, got, a)  # 出题器与账本互相校验
        common = dict(pair_id=pair_id, family=fkey, split=family_split(fkey), type=ptype,
                      version=ver, story=render(w, fam, ctx), target=A, obj=obj, scene=scene,
                      B=B, ledger_final=fin, family_spec=fam, shell="story")
        if cf:
            common["ledger_cf"] = cf
        items.append({**common, "qkind": qkind, "main": True, "dim": DIM[ptype],
                      "question": question, "options": o, "answer": a})
        ro = [fin["loc"], rng.choice([c for c in (c1, c2, c3) if c != fin["loc"]])]
        rng.shuffle(ro)
        if qkind != "reality":
            items.append({**common, "qkind": "ctrl_reality", "question": Q_REALITY.format(obj=obj),
                          "options": ro, "answer": fin["loc"]})
        else:
            so = [c1, rng.choice([c2, c3])]
            rng.shuffle(so)
            items.append({**common, "qkind": "ctrl_start", "question": Q_START.format(obj=obj),
                          "options": so, "answer": c1})
        for kind, q, copts, cans in extra_ctrl:
            co = list(copts)
            rng.shuffle(co)
            items.append({**common, "qkind": kind, "question": q, "options": co,
                          "answer": cans[0 if ver == "x" else 1]})
    return items
