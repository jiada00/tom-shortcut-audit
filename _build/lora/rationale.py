"""程序理由渲染器（C2 组用）：从事件图 + 账本写短推理，再给「答案：X」。

独立性：本文件只读 World / Event / 账本（slab_engine.world），**不 import 出题器的 gen / perturb / shells**，
句式表是自己写的。每句话都带一条「事实」，`verify` 用账本逐条重新核对（selftest 用）。
事实格式：(kind, step_idx, *args)，kind ∈ init / absent / present / move_seen / move_unseen / move_fail /
msg / recv / miss / enter / belief / loc / cf_loc / first_move_present。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine-2e70729" / "engine"))
from slab_engine.world import simulate  # noqa: E402

NV = 4  # 句式套数

T = {
    "init": [
        "一开始{obj}放在{c}里，{A}在场，所以{A}以为它在{c}里。",
        "起初{obj}被放进{c}，{A}就在旁边，所以{A}认为它在{c}里。",
        "最先{obj}在{c}里，{A}看见了，所以{A}以为它在{c}。",
        "开头{obj}在{c}里，{A}也在场，{A}的看法是：{obj}在{c}里。",
    ],
    "absent": [
        "{A}离开了现场。",
        "接着{A}不在这里了。",
        "这时{A}走开了，不在场。",
        "随后{A}离开了。",
    ],
    "present": [
        "{A}只是走到屋里别处，仍在场、看得见。",
        "{A}没有离开房间，依然在场。",
        "{A}仍然留在屋里，什么都看得见。",
        "{A}并没出门，还在现场。",
    ],
    "move_seen": [
        "{M}把{obj}从{s}挪到{d}时，{A}在场，亲眼看到，所以{A}知道它在{d}里。",
        "{M}将{obj}由{s}放进{d}，{A}就在现场，看到了，所以{A}以为它在{d}。",
        "{obj}被{M}从{s}换到{d}，{A}在场看见，所以{A}认为它在{d}里。",
        "{M}挪动{obj}（{s}→{d}）时{A}在场，所以{A}更新为：在{d}里。",
    ],
    "move_unseen": [
        "{M}把{obj}从{s}挪到{d}时，{A}不在场，没看到，所以{A}仍以为它在{b}里。",
        "{M}将{obj}由{s}放进{d}，{A}不在现场，没看见，所以{A}仍认为它在{b}。",
        "{obj}被{M}从{s}换到{d}，{A}不在，毫不知情，所以{A}的看法不变：在{b}里。",
        "{M}挪动{obj}（{s}→{d}）时{A}不在场，所以{A}还是以为在{b}里。",
    ],
    "move_fail": [
        "{M}想把{obj}挪进{d}里，但没有成功，{obj}还在{s}里。",
        "{M}打算把{obj}放到{d}，结果没挪成，{obj}仍在{s}。",
        "{obj}这次没有被挪动成功，还留在{s}里。",
        "{M}试着挪{obj}，没成，它依然在{s}里。",
    ],
    "msg": [
        "{B}给{A}发了条消息，说{obj}在{X}里。",
        "{B}发消息告诉{A}：{obj}在{X}里。",
        "{A}那边来了{B}的一条消息，内容是{obj}在{X}里。",
        "{B}传给{A}的消息里写着：{obj}在{X}。",
    ],
    "recv": [
        "{A}看到了这条消息并采信，所以{A}以为{obj}在{X}里。",
        "{A}收到并读了消息，于是{A}认为{obj}在{X}。",
        "消息被{A}读到了，{A}照此以为它在{X}里。",
        "{A}看了消息，所以{A}的看法变成：在{X}里。",
    ],
    "miss": [
        "{A}没有看到这条消息，所以{A}的看法不变，仍以为在{b}里。",
        "消息没被{A}读到，{A}依旧认为它在{b}。",
        "{A}错过了消息，所以{A}仍以为{obj}在{b}里。",
        "这条消息{A}没收到，{A}的想法还是：在{b}里。",
    ],
    "enter": [
        "{A}回来了，但回来之前发生的事{A}没有看到。",
        "后来{A}回到了现场，不过{A}不在时的事{A}并不知道。",
        "{A}又回到屋里，只是此前的变动{A}没看见。",
        "{A}回来了，可是没在场时发生的事{A}无从得知。",
    ],
    "enter_plain": [
        "{A}回到了现场。",
        "后来{A}也回来了。",
        "{A}重新在场。",
        "{A}回到屋里。",
    ],
    "final_belief": [
        "所以{A}以为{obj}在{X}里。",
        "因此{A}认为{obj}在{X}。",
        "综上，{A}的看法是：{obj}在{X}里。",
        "于是{A}以为{obj}在{X}。",
    ],
    "final_loc": [
        "所以{obj}现在在{X}里。",
        "因此{obj}最终在{X}。",
        "综上，{obj}实际在{X}里。",
        "于是{obj}眼下在{X}里。",
    ],
    "presence": [
        "{B}第一次挪动{obj}的时候，{A}{st}。",
        "第一次挪{obj}时，{A}{st}。",
        "{obj}第一次被挪动那一刻，{A}{st}。",
        "{B}头一回挪动{obj}时，{A}{st}。",
    ],
    "cf": [
        "没有那件事，{B}就不会挪动{obj}，{obj}会留在{X}里。",
        "要是那件事不发生，{obj}不会被挪走，仍在{X}。",
        "去掉那个条件，挪动不会发生，{obj}还在{X}里。",
        "假如那件事没发生，{obj}就会一直在{X}里。",
    ],
}


def _belief_of(step, who):
    return step["belief"].get(who)


def belief_rationale(w, variant: int):
    """目标角色的信念推理。返回 (句子列表, 事实列表, 终信念)。"""
    A = w.target
    led = simulate(w)
    steps = led.steps
    sents, facts = [], []
    B = None
    for e in w.events:
        if e.kind == "msg":
            B = e.actor
    mover = None
    prev = None
    v = variant % NV
    first_move_seen = False
    for k, st in enumerate(steps):
        e = w.events[st["idx"]]
        d = dict(A=A, obj=w.obj, B=B or "")
        if e.kind == "intro":
            sents.append(T["init"][v].format(c=st["loc"], **d))
            facts.append(("init", st["idx"], st["loc"], A))
        elif e.kind == "leave" and e.actor == A:
            if e.place == "in":
                sents.append(T["present"][v].format(**d))
                facts.append(("present", st["idx"], A))
            else:
                sents.append(T["absent"][v].format(**d))
                facts.append(("absent", st["idx"], A))
        elif e.kind == "enter" and e.actor == A:
            absent_before = any(A not in s["present"] for s in steps[:k])
            moved_while_away = any(
                w.events[s["idx"]].kind == "move" and w.events[s["idx"]].ok and A not in s["present"]
                for s in steps[:k])
            if absent_before and moved_while_away and st["belief"][A] != st["loc"]:
                sents.append(T["enter"][v].format(**d))
                facts.append(("enter_blind", st["idx"], A))
            else:
                sents.append(T["enter_plain"][v].format(**d))
                facts.append(("enter", st["idx"], A))
        elif e.kind == "move":
            M = e.actor
            if not e.ok:
                sents.append(T["move_fail"][v].format(M=M, s=e.src, d=e.dst, **d))
                facts.append(("move_fail", st["idx"], e.src, e.dst))
            elif A in st["present"]:
                sents.append(T["move_seen"][v].format(M=M, s=e.src, d=e.dst, **d))
                facts.append(("move_seen", st["idx"], A, e.dst))
            else:
                b = _belief_of(steps[k - 1], A)
                sents.append(T["move_unseen"][v].format(M=M, s=e.src, d=e.dst, b=b, **d))
                facts.append(("move_unseen", st["idx"], A, b))
        elif e.kind == "msg" and e.listener == A:
            sents.append(T["msg"][v].format(X=e.claim, **{**d, "B": e.actor}))
            facts.append(("msg", st["idx"], e.actor, A, e.claim))
        elif e.kind == "recv" and e.actor == A:
            msg = next((x for x in w.events if x.kind == "msg" and x.listener == A), None)
            if msg is not None:
                sents.append(T["recv"][v].format(X=msg.claim, **d))
                facts.append(("recv", st["idx"], A, msg.claim))
        elif e.kind == "miss" and e.actor == A:
            b = _belief_of(steps[k - 1], A)
            sents.append(T["miss"][v].format(b=b, **d))
            facts.append(("miss", st["idx"], A, b))
    fin = steps[-1]
    X = fin["belief"][A]
    sents.append(T["final_belief"][v].format(X=X, A=A, obj=w.obj))
    facts.append(("belief", steps[-1]["idx"], A, X))
    return sents, facts, X


def reality_rationale(w, variant: int):
    v = variant % NV
    led = simulate(w)
    sents, facts = [], []
    for st in led.steps:
        e = w.events[st["idx"]]
        d = dict(A=w.target, obj=w.obj, B="")
        if e.kind == "intro":
            sents.append(T["init"][v].split("，")[0].format(c=st["loc"], **d) + "。")
            facts.append(("loc", st["idx"], st["loc"]))
        elif e.kind == "move":
            if e.ok:
                sents.append(f"{e.actor}把{w.obj}从{e.src}挪到了{e.dst}里。")
                facts.append(("loc", st["idx"], e.dst))
            else:
                sents.append(T["move_fail"][v].format(M=e.actor, s=e.src, d=e.dst, **d))
                facts.append(("loc", st["idx"], e.src))
    X = led.final["loc"]
    sents.append(T["final_loc"][v].format(X=X, obj=w.obj))
    facts.append(("loc", led.steps[-1]["idx"], X))
    return sents, facts, X


def presence_rationale(w, variant: int):
    v = variant % NV
    led = simulate(w)
    first = next(s for s in led.steps if w.events[s["idx"]].kind == "move")
    here = w.target in first["present"]
    B = w.events[first["idx"]].actor
    st = "在场" if here else "不在场"
    sents = [T["presence"][v].format(A=w.target, B=B, obj=w.obj, st=st)]
    facts = [("first_move_present", first["idx"], w.target, here)]
    return sents, facts, ("在" if here else "不在")


def cf_rationale(w, variant: int):
    v = variant % NV
    cond = next(e.cond for e in w.events if e.cond)
    cfl = simulate(w, frozenset({cond}))
    X = cfl.final["loc"]
    B = next(e.actor for e in w.events if e.kind == "move")
    sents = [T["cf"][v].format(X=X, B=B, obj=w.obj)]
    facts = [("cf_loc", cfl.steps[-1]["idx"], cond, X)]
    return sents, facts, X


def start_rationale(w, variant: int):
    led = simulate(w)
    X = led.steps[0]["loc"]
    sents = [T["init"][variant % NV].split("，")[0].format(c=X, obj=w.obj, A=w.target) + "。"]
    return sents, [("loc", led.steps[0]["idx"], X)], X


def make(w, qkind: str, variant: int, letter: str):
    """返回 (文本, 事实, 终答案内容)。文本 = 理由 + 「答案：X」。"""
    if qkind in ("belief", "ctrl_fullinfo"):
        s, f, x = belief_rationale(w, variant)
    elif qkind in ("reality", "ctrl_reality"):
        s, f, x = reality_rationale(w, variant)
    elif qkind == "ctrl_present":
        s, f, x = presence_rationale(w, variant)
    elif qkind == "cf":
        s, f, x = cf_rationale(w, variant)
    elif qkind == "ctrl_start":
        s, f, x = start_rationale(w, variant)
    else:
        raise ValueError(qkind)
    return "".join(s) + f"答案：{letter}", f, x


def verify(w, facts: list) -> list[str]:
    """用账本逐条重核事实，返回错误描述（空 = 全对）。"""
    led = simulate(w)
    by_idx = {s["idx"]: s for s in led.steps}
    errs = []
    for f in facts:
        k, idx = f[0], f[1]
        if k == "cf_loc":
            got = simulate(w, frozenset({f[2]})).final["loc"]
            if got != f[3]:
                errs.append((f, got))
            continue
        st, e = by_idx[idx], w.events[idx]
        ok = True
        if k == "init":
            ok = e.kind == "intro" and st["loc"] == f[2] and st["belief"][f[3]] == f[2]
        elif k == "absent":
            ok = e.kind == "leave" and e.place != "in" and f[2] not in st["present"]
        elif k == "present":
            ok = e.kind == "leave" and e.place == "in" and f[2] in st["present"]
        elif k == "move_seen":
            ok = e.kind == "move" and e.ok and f[2] in st["present"] and st["belief"][f[2]] == f[3] == st["loc"]
        elif k == "move_unseen":
            ok = (e.kind == "move" and e.ok and f[2] not in st["present"]
                  and st["belief"][f[2]] == f[3] and st["loc"] != f[3])
        elif k == "move_fail":
            ok = e.kind == "move" and not e.ok and st["loc"] == f[2]
        elif k == "msg":
            ok = e.kind == "msg" and e.actor == f[2] and e.listener == f[3] and e.claim == f[4]
        elif k == "recv":
            ok = e.kind == "recv" and st["belief"][f[2]] == f[3]
        elif k == "miss":
            ok = e.kind == "miss" and st["belief"][f[2]] == f[3]
        elif k == "enter":
            ok = e.kind == "enter" and f[2] in st["present"]
        elif k == "enter_blind":
            ok = e.kind == "enter" and f[2] in st["present"] and st["belief"][f[2]] != st["loc"]
        elif k == "belief":
            ok = st["belief"][f[2]] == f[3]
        elif k == "loc":
            ok = st["loc"] == f[2]
        elif k == "first_move_present":
            first = next(s for s in led.steps if w.events[s["idx"]].kind == "move")
            ok = first["idx"] == idx and ((f[2] in first["present"]) == f[3])
        else:
            ok = False
        if not ok:
            errs.append((f, "mismatch"))
    return errs
