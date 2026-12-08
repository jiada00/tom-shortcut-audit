"""事件图（世界）与真值账本。

五维：空间（物品在哪、角色在屋里还是屋外）· 时间（时钟时间，叙述顺序可与发生顺序不同）·
因果（事件依赖的条件，可做反事实推演）· 主角（谁做的，含别称）· 意向（每个角色以为物品在哪）。
世界只由少数原语组成，账本由 `simulate` 确定性推出，答案只从账本取。
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Event:
    kind: str  # intro | leave | stay | enter | idle | move | msg | recv | miss | state | filler
    actor: str = ""
    obj: str = ""
    src: str = ""
    dst: str = ""
    listener: str = ""
    claim: str = ""  # msg 声称物品所在容器
    text_id: str = ""  # 渲染时选用的句式
    text: str = ""  # 非空则原样渲染（第二步各型自己拼句）
    t: float | None = None  # 时钟时间；None = 沿用叙述上一事件的时间
    cond: str = ""  # 本事件依赖的条件 id（state 事件则是它确立的条件）；反事实时按 id 删去
    place: str = ""  # leave 专用："in" = 走到屋里另一处（仍在场，看得见），默认离开房间
    ok: bool = True  # move 专用：False = 想挪没挪成


@dataclass
class World:
    scene: str
    chars: list[str]
    obj: str
    containers: list[str]
    events: list[Event]
    target: str  # 被提问信念的角色


@dataclass
class Ledger:
    """按发生顺序的状态快照；每步带 idx = 该事件在叙述中的位置。"""

    steps: list[dict] = field(default_factory=list)

    @property
    def final(self) -> dict:
        return self.steps[-1]

    def at(self, idx: int) -> dict:
        return next(s for s in self.steps if s["idx"] == idx)


def chronological(events: list[Event]) -> list[int]:
    """叙述顺序 → 发生顺序。没写时间的事件沿用叙述上一事件的时间（同刻按叙述先后）。"""
    keyed, cur = [], 0.0
    for i, e in enumerate(events):
        if e.t is not None:
            cur = e.t
        keyed.append((cur, i))
    return [i for _, i in sorted(keyed)]


def simulate(w: World, drop: frozenset[str] = frozenset()) -> Ledger:
    """drop：反事实推演时删去的条件 id——确立它的 state 事件和依赖它的事件都不发生。"""
    present: set[str] = set()
    loc: str | None = None
    belief: dict[str, str | None] = {c: None for c in w.chars}
    saw_move: dict[str, bool] = {c: False for c in w.chars}
    pending: dict[str, str] = {}  # 已发出、尚未确认收到的消息
    led = Ledger()
    for i in chronological(w.events):
        e = w.events[i]
        if e.cond and e.cond in drop:
            continue
        if e.kind == "intro":
            present = set(w.chars)
            loc = e.dst
            for c in present:
                belief[c] = loc
        elif e.kind == "leave":
            if e.place != "in":
                present.discard(e.actor)
        elif e.kind == "enter":
            present.add(e.actor)
        elif e.kind == "move":
            assert e.actor in present and loc == e.src, (e, present, loc)
            if e.ok:
                loc = e.dst
                for c in present:  # 在场即看见
                    belief[c] = loc
                    saw_move[c] = True
        elif e.kind == "msg":
            if e.claim:
                pending[e.listener] = e.claim
        elif e.kind == "recv":  # 确认收到：采信消息内容
            if e.actor in pending:
                belief[e.actor] = pending.pop(e.actor)
        elif e.kind == "miss":  # 没收到：消息作废
            pending.pop(e.actor, None)
        # stay / idle / state / filler 不改位置与信念
        led.steps.append(
            {
                "idx": i,
                "event": e.kind,
                "t": e.t,
                "present": sorted(present),
                "loc": loc,
                "belief": dict(belief),
                "saw_move": dict(saw_move),
            }
        )
    return led
