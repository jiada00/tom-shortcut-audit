"""第一维「谁知道什么」账本（exp023，010 §二）。

与 world.py 并存、不改它：旧题照旧重放。本模块把「单物品单属性」推广成多条信息、多条传递链：
在场（每人每步在哪个房间）· 信息传递 gains · 阻断 blocks · 知识状态 know · 二阶 meta。

房间模型：每个角色在一个房间里（`place` / `goto` 事件），事件发生在某房间，**在场 = 同房间**。
这样「在场 / 不在场」「送达 / 未送达」都是同一个关系——「事件房间 == 某人所在房间」——
所以两版只差一个房间词，且该词集在两种极性下都出现（010 §五 槽词交叉）。
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

KINDS = {"place", "goto", "reveal", "change", "tell", "doubt", "filler"}


@dataclass(frozen=True)
class KEvent:
    kind: str
    actor: str = ""  # place/goto：移动者；reveal/change：宣布者（可空，非空则须在场）；tell：说者；doubt：不信的人
    room: str = ""  # place/goto：目的房间；reveal/change/tell(face)：事件房间；tell(remote)：被呼叫的房间
    info: str = ""
    val: str = ""  # reveal/change：新真值；tell：声称的值（空 = 照说者手里的值）
    audience: tuple = ()  # tell：想告知的人（渲染用；remote 时据此记未送达）
    channel: str = "face"  # face | remote
    lie: bool = False  # tell：说者不持有而编造（hops 记 1，fabricated）
    t: str = ""  # 钟点标签（B 型）
    text: str = ""  # filler 的原样文本（可含流言里的候选值，不产生任何 gains）
    tag: str = ""  # 生成器标注（如 distractor / flip），账本不读


@dataclass
class KLedger:
    steps: list[dict] = field(default_factory=list)
    gains: list[dict] = field(default_factory=list)
    blocks: list[dict] = field(default_factory=list)
    truth: dict = field(default_factory=dict)  # info -> 最终真值
    truth_hist: dict = field(default_factory=dict)  # info -> [(step_idx, val)]
    know: dict = field(default_factory=dict)  # 终态 know[c][i]
    rooms: dict = field(default_factory=dict)  # 终态房间


class LedgerError(ValueError):
    pass


def simulate_k(chars: list[str], events: list[KEvent], drop: frozenset[int] = frozenset()) -> KLedger:
    """按叙述顺序（= 发生顺序）推账本。drop：反事实时跳过的事件下标。违反不变量即抛 LedgerError。"""
    led = KLedger()
    room: dict[str, str | None] = {c: None for c in chars}
    know: dict[str, dict[str, dict]] = {c: {} for c in chars}
    truth: dict[str, str] = {}

    def occupants(r: str) -> list[str]:
        return [c for c in chars if room[c] == r]

    for idx, e in enumerate(events):
        if idx in drop:
            continue
        if e.kind not in KINDS:
            raise LedgerError(f"未知事件 {e.kind}")
        present: list[str] = []
        if e.kind in ("place", "goto"):
            room[e.actor] = e.room
            present = occupants(e.room)
        elif e.kind in ("reveal", "change"):
            if e.actor and room[e.actor] != e.room:
                raise LedgerError(f"宣布者不在场 {idx} {e}")
            present = occupants(e.room)
            truth[e.info] = e.val
            led.truth_hist.setdefault(e.info, []).append((idx, e.val))
            for c in present:
                prev = know[c].get(e.info)
                know[c][e.info] = dict(val=e.val, since=idx, via="witness", src="", hops=0, prev=prev,
                                       fabricated=False, distrusted=False)
                led.gains.append(dict(who=c, info=e.info, val=e.val, via="witness", src="", hops=0,
                                      witnesses=list(present), step_idx=idx, fabricated=False))
            for c in chars:
                if c not in present:
                    led.blocks.append(dict(who=c, info=e.info, path=(idx, c), reason="left", step_idx=idx))
        elif e.kind == "tell":
            sp = e.actor
            if room[sp] is None:
                raise LedgerError(f"说者未就位 {idx}")
            if e.channel == "face":
                if room[sp] != e.room:
                    raise LedgerError(f"当面告知须在说者所在房间 {idx}")
                for a in e.audience:
                    if room[a] != e.room:
                        raise LedgerError(f"听者不在场 {idx} {a}")
                hearers = [c for c in occupants(e.room) if c != sp]
                witnesses = occupants(e.room)
            else:
                if room[sp] == e.room:
                    raise LedgerError(f"远程告知的目的房间不能是说者自己所在 {idx}")
                hearers = occupants(e.room)
                witnesses = []
            held = know[sp].get(e.info)
            if e.lie:
                claim, hops, fab = e.val, 1, True
            elif held is not None:
                claim, hops, fab = (e.val or held["val"]), held["hops"] + 1, False
            else:
                claim, hops, fab = "", 0, False
            present = occupants(room[sp])
            if claim == "":  # 说者不持有也不编造：没有人获得
                for a in e.audience:
                    led.blocks.append(dict(who=a, info=e.info, path=(idx, a), reason="speaker_ignorant", step_idx=idx))
            else:
                for c in hearers:
                    prev = know[c].get(e.info)
                    know[c][e.info] = dict(val=claim, since=idx, via="told", src=sp, hops=hops, prev=prev,
                                           fabricated=fab, distrusted=False)
                    led.gains.append(dict(who=c, info=e.info, val=claim, via="told", src=sp, hops=hops,
                                          witnesses=list(witnesses), step_idx=idx, fabricated=fab))
                for a in e.audience:
                    if a not in hearers:
                        led.blocks.append(dict(who=a, info=e.info, path=(idx, a),
                                               reason="undelivered", step_idx=idx))
        elif e.kind == "doubt":
            k = know[e.actor].get(e.info)
            if k is None or k["via"] != "told":
                raise LedgerError(f"doubt 须对应一次告知 {idx}")
            know[e.actor][e.info] = k["prev"] if k["prev"] is not None else None
            if know[e.actor][e.info] is None:
                del know[e.actor][e.info]
            led.blocks.append(dict(who=e.actor, info=e.info, path=(k["since"], e.actor), reason="doubt", step_idx=idx))
        # filler 不改任何状态
        led.steps.append(dict(idx=idx, kind=e.kind, present=sorted(present),
                              rooms=dict(room), know=copy.deepcopy(know), truth=dict(truth)))
    led.truth = dict(truth)
    led.know = know
    led.rooms = dict(room)
    return led


def know_at(led: KLedger, who: str, info: str, step_idx: int | None = None):
    """who 在（叙述位置 step_idx 之后）对 info 的知识：{val, via, src, hops, stale} 或 None。"""
    if step_idx is None:
        st = led.steps[-1]
    else:
        cand = [s for s in led.steps if s["idx"] <= step_idx]
        st = cand[-1] if cand else None
        if st is None:
            return None
    k = st["know"].get(who, {}).get(info)
    if k is None:
        return None
    return dict(val=k["val"], via=k["via"], src=k["src"], hops=k["hops"], since=k["since"],
                stale=(k["val"] != st["truth"].get(info)), fabricated=k["fabricated"])


def meta_knows(led: KLedger, x: str, y: str, info: str) -> bool:
    """二阶：x 知道「y 知道 info」当且仅当 x 是 y 获得 info 那一步的 witnesses 之一，
    且之后没有 x 没看见的 change。远程私信没有 witnesses。"""
    ys = [g for g in led.gains if g["who"] == y and g["info"] == info]
    if not ys:
        return False
    g = ys[-1]
    if x not in g["witnesses"]:
        return False
    for s in led.steps:
        if s["idx"] > g["step_idx"] and s["kind"] == "change":
            ev = next((gg for gg in led.gains if gg["step_idx"] == s["idx"] and gg["info"] == info), None)
            if ev is not None and x not in ev["witnesses"]:
                # x 不在场于该 change（change 的 gains 的 witnesses 是当时在场者）
                return False
            if ev is None:
                return False
    return True


def enumerate_paths(chars: list[str], events: list[KEvent], info: str) -> set[tuple]:
    """独立路径枚举器（010 S13）：只读事件序列，不读账本的 blocks。
    返回「本该有机会获知、却被挡住」的路径集合 {(事件序号, 谁)}。
    规则：reveal/change × 每个不在事件房间的角色；tell × 每个未送达的听者（不在被呼叫房间 / 说者不持有）。"""
    room: dict[str, str | None] = {c: None for c in chars}
    held: dict[str, bool] = {c: False for c in chars}
    told_to: dict[str, int] = {}
    paths: set[tuple] = set()
    for idx, e in enumerate(events):
        if e.kind in ("place", "goto"):
            room[e.actor] = e.room
        elif e.kind in ("reveal", "change") and e.info == info:
            here = {c for c in chars if room[c] == e.room}
            for c in chars:
                if c in here:
                    held[c] = True
                else:
                    paths.add((idx, c))
        elif e.kind == "tell" and e.info == info:
            sp = e.actor
            dest = room[sp] if e.channel == "face" else e.room
            hear = {c for c in chars if room[c] == dest and c != sp}
            speaker_ok = held[sp] or e.lie
            for a in e.audience:
                if (a not in hear) or not speaker_ok:
                    paths.add((idx, a))
            if speaker_ok:
                for c in hear:
                    held[c] = True
                    told_to[c] = idx
        elif e.kind == "doubt" and e.info == info:
            if e.actor in told_to:
                paths.add((told_to[e.actor], e.actor))
    return paths


def certificate_ok(led: KLedger, chars: list[str], events: list[KEvent], info: str) -> tuple[bool, int]:
    """G-ledger-2 + S13：枚举器的路径集 == 账本 blocks 的路径集（只看该 info）。返回 (相等?, 路径数 = k_min)。"""
    en = enumerate_paths(chars, events, info)
    bl = {tuple(b["path"]) for b in led.blocks if b["info"] == info}
    return en == bl, len(en)


def provenance_ok(led: KLedger, events: list[KEvent]) -> bool:
    """G-ledger-2 的另一半：每个 gain 的 step_idx 指向一个确实发生的 reveal/change/tell，
    told 的 src 是该 tell 的说者，witness 的 src 空。"""
    for g in led.gains:
        e = events[g["step_idx"]]
        if g["via"] == "witness" and e.kind not in ("reveal", "change"):
            return False
        if g["via"] == "told" and (e.kind != "tell" or e.actor != g["src"]):
            return False
    for b in led.blocks:
        if b["step_idx"] >= len(events):
            return False
    return True


def witness_set(led: KLedger, info: str) -> set[str]:
    """G-ledger-4：目标信息所有 hops=0 获得者（亲眼见到的人）。"""
    return {g["who"] for g in led.gains if g["info"] == info and g["via"] == "witness"}


def replay_equal(chars: list[str], events: list[KEvent]) -> bool:
    """G-ledger-1：重放两遍结果一致。"""
    a = simulate_k(chars, events)
    b = simulate_k(chars, events)
    return a.gains == b.gains and a.blocks == b.blocks and a.know == b.know


def belief2(led: KLedger, x: str, y: str, info: str):
    """二阶信念（v8 D2 格，010 §0.10）：x 以为 y 认为 info 是什么 = y 对 info 的各次获得里，
    x 亲眼看见（x ∈ 该次获得的 witnesses）的**最后一次**的值；x 一次都没看见 → None。
    y 之后在 x 不在场时又更新了，x 的估计不跟着变（这正是 D2 要考的）。远程告知没有 witnesses。"""
    gs = [g for g in led.gains if g["who"] == y and g["info"] == info and x in g["witnesses"]]
    return gs[-1]["val"] if gs else None
