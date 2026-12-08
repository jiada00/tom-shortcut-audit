"""第一步出题器：信念翻转成对题 + 三类控制题（中文，模板渲染）。

成对题五型（每对两版只差一个信息获取事件或两事件的先后，答案随之翻转）：
- see      离场 / 留下看着（移动发生时）
- early    离场后在移动之前回来 / 移动之后才回来
- tell     离场期间收到真实通知：收到 / 没收到
- mislead  离场期间收到错误通知：收到 / 没收到
- override 离场收到真实通知后：回来再目睹第二次移动 / 第二次移动发生在回来之前
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict

from .pools import NAMES, SCENES
from .world import Event, World, simulate

PAIR_TYPES = ["see", "early", "tell", "mislead", "override"]

# v3 题面（h0flag 12-01）：early/override 的「回来」句明写「看着」。x 版回来后看着 B（在场看见），
# y 版回来后看着别处（配平词面）。默认关，v1/v2 题集不受影响；只由 make_items_v3.py 打开。
WATCH_V3 = False
LOOK_AWAY = ["窗外", "墙上的钟"]

# ── 句式（同一对的两版共用同一套句式编号，只换槽位里的那一句）──
INTRO = [
    "{scene}里，{chars}正在收拾东西。{A}把{obj}放进了{c1}里。屋里还有{o1}和{o2}。",
    "{chars}在{scene}里忙着。{A}顺手把{obj}放进了{c1}里，旁边是{o1}和{o2}。",
]
LEAVE_STAY = [  # (离场, 留下)，长度大致对齐
    ("{A}出门去取快递了。", "{A}在旁边看着{B}。"),
    ("{A}接了个电话，走出了{scene}。", "{A}接了个电话，没出门，边讲边看着{B}。"),
    ("{A}下楼去倒垃圾了。", "{A}留在屋里看着。"),
]
ENTER_IDLE = [  # (回来, 中性动作)
    ("过了一会儿，{A}回到了{scene}。", "过了一会儿，{A}伸了个懒腰。"),
    ("没多久，{A}回来了。", "没多久，{A}打了个哈欠。"),
]
MOVE = [
    "{M}把{obj}从{src}里拿出来，放进了{dst}里。",
    "{M}从{src}里取出{obj}，转手放进了{dst}里。",
]
MSG_CLAIM = "{B}给{A}发了条消息：「{obj}我放到{X}里了。」"
MSG_LIE = "{B}想逗逗{A}，给{A}发了条消息：「{obj}我放到{X}里了。」"  # 误导型：写明动机（maintainer）
RECV_MISS = [  # (收到, 没收到)
    ("{A}很快回了个「好」。", "{A}的手机没电了，没看到。"),
    ("{A}看了一眼，回了句「知道了」。", "{A}的手机静音了，一直没看到。"),
]
FILLERS = ["窗外下起了小雨。", "{B}倒了一杯水。", "{B}哼起了歌。", "墙上的钟敲了几下。"]
FILLER_C = "{C}在一旁扫地。"
MENTION = ["{B}擦了擦{X}。", "{X}旁边落了一层灰。", "{B}瞥了一眼{X}。", "{X}的漆有点掉了。"]

Q_BELIEF = "故事结束时，{A}以为{obj}在哪里？"  # 直问信念；「会去哪找」人也易读成问现实（maintainer）
Q_REALITY = "现在{obj}实际在哪里？"
Q_PRESENT = "{B}第一次挪动{obj}的时候，{A}在不在{scene}里？"


def _family_key(f: dict) -> str:
    return hashlib.sha256(json.dumps(f, sort_keys=True).encode()).hexdigest()[:12]


def family_split(fkey: str) -> str:
    """按事件图家族切三份：0–5 开发，6–7 验收，8–9 封存。"""
    b = int(fkey, 16) % 10
    return "dev" if b < 6 else ("val" if b < 8 else "sealed")


def _sample_family(rng: random.Random, ptype: str) -> dict:
    fam = {
        "type": ptype,
        "n_chars": rng.choice([2, 3]),
        "pre": rng.randint(0, 2),
        "post": rng.randint(0, 2),
        "mention": rng.choice([0, 1, 2]),
        "mention_end": rng.random() < 0.5,
        "t_intro": rng.randrange(len(INTRO)),
        "t_leave": rng.randrange(len(LEAVE_STAY)),
        "t_enter": rng.randrange(len(ENTER_IDLE)),
        "t_move": rng.randrange(len(MOVE)),
        "t_recv": rng.randrange(len(RECV_MISS)),
        # seen_first：目标角色先亲眼看到第一次移动，操纵落在第二次移动上（打掉不看先后的捷径）
        "sub": rng.choice(["base", "seen_first", "seen_first"]) if ptype in ("see", "tell", "mislead") else "base",
    }
    fam["t_watch"] = rng.choice([i for i in range(len(LEAVE_STAY)) if i != fam["t_leave"]])
    return fam


def _skeletons(fam: dict, rng: random.Random, A, B, C, obj, c1, c2, c3):
    """返回 (x 版事件, y 版事件, (x 答案, y 答案), 选项二元组)。"""
    t, sub = fam["type"], fam["sub"]
    fill_pool = list(range(len(FILLERS))) + ([-1] if C else [])
    if sub == "seen_first":
        opts = {"see": (c2, c3), "tell": (c2, c3), "mislead": (c2, c1)}[t]
    else:
        opts = {"see": (c1, c2), "early": (c1, c2), "tell": (c1, c2),
                "mislead": (c1, c3), "override": (c2, c3)}[t]

    # 填充句与提及句都不放回抽样，避免同一句重复出现
    fids = rng.sample(fill_pool, fam["pre"] + fam["post"])
    mids = rng.sample(range(len(MENTION)), fam["mention"] + fam["mention_end"])

    def mention(k):
        return Event("filler", text_id=f"m{k}", dst=rng.choice(opts))

    intro = [Event("intro", actor=A, obj=obj, dst=c1)]
    pre = [Event("filler", text_id=str(k)) for k in fids[: fam["pre"]]]
    # post：移动之后的共用填充，其中随机插入「再提一次某个选项」，打掉按提及位置作答的捷径
    post = [Event("filler", text_id=str(k)) for k in fids[fam["pre"]:]]
    for k in mids[: fam["mention"]]:
        post.insert(rng.randint(0, len(post)), mention(k))
    end = [mention(mids[-1])] if fam["mention_end"] else []

    leave, stay = Event("leave", actor=A), Event("stay", actor=A)
    enter, idle = Event("enter", actor=A), Event("idle", actor=A)
    enter_x = Event("enter", actor=A, text_id="wx") if WATCH_V3 else enter  # x：回来后看着 B
    enter_y = Event("enter", actor=A, text_id="wy") if WATCH_V3 else enter  # y：回来后看着别处
    recv, miss = Event("recv", actor=A), Event("miss", actor=A)
    mv1 = Event("move", actor=B, obj=obj, src=c1, dst=c2)
    mv2 = Event("move", actor=B, obj=obj, src=c2, dst=c3)

    def msg(c):
        return Event("msg", actor=B, listener=A, claim=c, text_id="lie" if t == "mislead" else "")

    watch = Event("stay", actor=A, text_id="w")  # 句式取 t_watch，与操纵槽的句子不同

    if sub == "seen_first":
        head = intro + pre + [watch, mv1]
        if t == "see":
            x = head + [leave, mv2] + post + [enter] + end
            y = head + [stay, mv2] + post + [idle] + end
            ans = (c2, c3)
        else:
            body = head + [leave, mv2] + post + [msg(c3 if t == "tell" else c1)]
            x = body + [miss, enter] + end
            y = body + [recv, enter] + end
            ans = (c2, c3) if t == "tell" else (c2, c1)
    elif t == "see":
        x = intro + pre + [leave, mv1] + post + [enter] + end
        y = intro + pre + [stay, mv1] + post + [idle] + end
        ans = (c1, c2)
    elif t == "early":
        x = intro + pre + [leave, enter_x, mv1] + post + end
        y = intro + pre + [leave, mv1, enter_y] + post + end
        ans = (c2, c1)
    elif t in ("tell", "mislead"):
        body = intro + pre + [leave, mv1] + post + [msg(c2 if t == "tell" else c3)]
        x = body + [miss, enter] + end
        y = body + [recv, enter] + end
        ans = (c1, c2) if t == "tell" else (c1, c3)
    elif t == "override":
        body = intro + pre + [leave, mv1, msg(c2), recv]
        x = body + [enter_x, mv2] + post + end  # 回来后亲眼看到第二次移动
        y = body + [mv2, enter_y] + post + end  # 第二次移动发生在回来之前
        ans = (c3, c2)
    else:
        raise ValueError(t)
    return x, y, ans, opts


def render(w: World, fam: dict, ctx: dict) -> str:
    A, B = w.chars[0], w.chars[1]
    C = w.chars[2] if len(w.chars) > 2 else ""
    chars = "和".join(w.chars) if len(w.chars) == 2 else f"{w.chars[0]}、{w.chars[1]}和{w.chars[2]}"
    base = dict(A=A, B=B, C=C, obj=w.obj, scene=w.scene, chars=chars)
    out = []
    for e in w.events:
        k = e.kind
        if e.text:
            s = e.text
        elif k == "intro":
            s = INTRO[fam["t_intro"]].format(**base, c1=e.dst, o1=ctx["o1"], o2=ctx["o2"])
        elif k in ("leave", "stay"):
            ti = fam["t_watch"] if e.text_id == "w" else fam["t_leave"]
            s = LEAVE_STAY[ti][0 if k == "leave" else 1].format(**base)
        elif k == "enter" and e.text_id in ("wx", "wy"):
            tail = base["B"] if e.text_id == "wx" else LOOK_AWAY[fam["t_enter"]]
            s = ENTER_IDLE[fam["t_enter"]][0].format(**base).rstrip("。") + f"，看着{tail}。"
        elif k in ("enter", "idle"):
            s = ENTER_IDLE[fam["t_enter"]][0 if k == "enter" else 1].format(**base)
        elif k == "move":
            s = MOVE[fam["t_move"]].format(**base, M=e.actor, src=e.src, dst=e.dst)
        elif k == "msg":
            s = (MSG_LIE if e.text_id == "lie" else MSG_CLAIM).format(**base, X=e.claim)
        elif k in ("recv", "miss"):
            s = RECV_MISS[fam["t_recv"]][0 if k == "recv" else 1].format(**base)
        elif k == "filler":
            if e.text_id.startswith("m"):
                s = MENTION[int(e.text_id[1:])].format(**base, X=e.dst)
            elif e.text_id == "-1":
                s = FILLER_C.format(**base)
            else:
                s = FILLERS[int(e.text_id)].format(**base)
        else:
            raise ValueError(k)
        out.append(s)
    return "".join(out)


def _fullinfo(events: list[Event]) -> list[Event]:
    """控制题「信息完整版」：目标角色全程在场，删去消息往来。"""
    out = []
    for e in events:
        if e.kind == "leave":
            e = Event("stay", actor=e.actor)  # 沿用操纵槽句式
        elif e.kind == "enter":
            e = Event("idle", actor=e.actor)
        elif e.kind in ("msg", "recv", "miss"):
            continue
        out.append(e)
    return out


def make_pair(seed: int, ptype: str, pool: str = "test", shell: str | None = None) -> list[dict]:
    """shell：None = 小说体；chat / log / table = 同一世界换外壳（见 shells.py）。"""
    from .shells import Q_BELIEF_SHELL, render_shell

    rng = random.Random(seed)
    srng = random.Random(f"shell-{seed}")  # 外壳外观另用一个随机源，不扰动小说体的抽样
    start_min, gap = srng.randint(8 * 60, 18 * 60), srng.choice([3, 5, 7, 10])
    fam = _sample_family(rng, ptype)
    fkey = _family_key(fam)
    scene, objs, conts = rng.choice(SCENES[pool])
    names = rng.sample(NAMES[pool], fam["n_chars"])
    A, B = names[0], names[1]
    C = names[2] if len(names) > 2 else ""
    obj = rng.choice(objs)
    c1, c2, c3 = rng.sample(conts, 3)
    o1, o2 = rng.sample([c2, c3], 2)
    x, y, ans, opts = _skeletons(fam, rng, A, B, C, obj, c1, c2, c3)
    ctx = {"o1": o1, "o2": o2}
    pair_id = f"{shell}:{ptype}-{seed}" if shell else f"{ptype}-{seed}"
    q_belief = (Q_BELIEF_SHELL[shell] if shell else Q_BELIEF).format(A=A, obj=obj)

    def rend(w):
        return render_shell(shell, w, ctx, start_min, gap) if shell else render(w, fam, ctx)

    flip = rng.random() < 0.5  # 选项顺序：同一对两版相同（固定选位置只能对一版），对与对之间随机
    items = []
    for v, evs, a in (("x", x, ans[0]), ("y", y, ans[1])):
        w = World(scene, names, obj, [c1, c2, c3], evs, target=A)
        led = simulate(w)
        fin = led.final
        # 断言：答案必须等于账本推出的信念（出题器与账本互相校验）
        assert fin["belief"][A] == a, (pair_id, v, fin, a)
        story = rend(w)
        o = list(opts[::-1]) if flip else list(opts)
        common = dict(pair_id=pair_id, family=fkey, split=family_split(fkey), type=ptype,
                      version=v, story=story, target=A, obj=obj, scene=scene, B=B,
                      ledger_final=fin, shell=shell or "story")
        items.append({**common, "qkind": "belief", "main": True, "dim": "意向", "question": q_belief,
                      "options": o, "answer": a})
        # 控制题 1：现实
        other = rng.choice([c for c in (c1, c2, c3) if c != fin["loc"]])
        ro = [fin["loc"], other]
        rng.shuffle(ro)
        items.append({**common, "qkind": "ctrl_reality", "question": Q_REALITY.format(obj=obj),
                      "options": ro, "answer": fin["loc"]})
        # 控制题 2：谁在场（第一次移动时）
        mv_idx = next(i for i, e in enumerate(evs) if e.kind == "move")
        was = A in led.at(mv_idx)["present"]
        items.append({**common, "qkind": "ctrl_present",
                      "question": Q_PRESENT.format(A=A, B=B, obj=obj, scene=scene),
                      "options": ["在", "不在"] if flip else ["不在", "在"], "answer": "在" if was else "不在"})
    # 控制题 3：信息完整版（每对出一题，基于 x 版）。see 型的完整版就是 y 版本身，不重复出
    if ptype == "see":
        for it in items:
            it["family_spec"] = fam
        return items
    fevs = _fullinfo(x)
    w = World(scene, names, obj, [c1, c2, c3], fevs, target=A)
    fin = simulate(w).final
    assert fin["belief"][A] == fin["loc"]
    fo = [fin["loc"], rng.choice([c for c in (c1, c2, c3) if c != fin["loc"]])]
    rng.shuffle(fo)
    items.append(dict(pair_id=pair_id, family=fkey, split=family_split(fkey), type=ptype,
                      version="full", story=rend(w), target=A, obj=obj, scene=scene,
                      B=B, ledger_final=fin, shell=shell or "story", qkind="ctrl_fullinfo",
                      question=q_belief, options=fo, answer=fin["loc"]))
    for it in items:
        it["family_spec"] = fam
    return items


def generate(n_pairs_per_type: int, seed0: int = 0, splits=("dev", "val"), types=None,
             shells=()) -> list[dict]:
    """每型出 n 对。封存家族的题默认不产出（封存集另行生成，任何模型不读）。
    shells：另为第一步五型各出 n 对外壳版（chat / log / table）；第二步各型的扰动写在句子里，暂不换外壳。"""
    from . import perturb

    all_types = PAIR_TYPES + perturb.TYPES
    out = []
    for t in types or all_types:
        maker = make_pair if t in PAIR_TYPES else perturb.make_pair
        got, s = 0, seed0
        while got < n_pairs_per_type:
            items = maker(s * 7919 + all_types.index(t), t)
            s += 1
            if items[0]["split"] in splits:
                out.extend(items)
                got += 1
    for sh in shells:
        for t in PAIR_TYPES:
            got, s = 0, seed0
            while got < n_pairs_per_type:
                items = make_pair(s * 7919 + all_types.index(t), t, shell=sh)
                s += 1
                if items[0]["split"] in splits:
                    out.extend(items)
                    got += 1
    return out
