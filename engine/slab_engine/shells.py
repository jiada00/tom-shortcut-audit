"""第三步：多外壳渲染。同一个世界（事件 + 账本不变），换成非小说的呈现格式。

- chat  对话记录：台词 + 括号里的舞台说明（FANToM 式：不在场的人听不到）
- log   操作日志：门禁、物品登记、短信状态，按时间排序
- table 同一份日志排成表格

外壳只改写法，不改事件，所以答案仍由同一本账推出。
日志与表格按发生顺序排列（日志天然如此）；对话记录按叙述顺序。
"""
from __future__ import annotations

from .gen import FILLERS, MENTION
from .world import World, chronological

SHELLS = ["chat", "log", "table"]

Q_BELIEF_SHELL = {
    "chat": "对话结束时，{A}以为{obj}在哪里？",
    "log": "记录结束时，{A}以为{obj}在哪里？",
    "table": "表格记录结束时，{A}以为{obj}在哪里？",
}

_CHAT_FILLER = ["{B}：外面好像下雨了。", "{B}：我去倒杯水。", "{B}：（哼着歌）", "{B}：几点了？", "{C}：我先扫一下地。"]
_CHAT_MENTION = ["{B}：这{X}该擦擦了。", "{B}：{X}旁边好多灰。", "{B}：（看了一眼{X}）", "{B}：{X}的漆都掉了。"]
_LOG_FILLER = ["环境：开始下雨", "备注：{B} 倒水", "备注：{B} 播放音乐", "备注：时钟报时", "保洁：{C} 扫地"]
_LOG_MENTION = ["保洁：{B} 擦拭 {X}", "巡查：{X} 积灰", "巡查：{B} 查看 {X}", "巡查：{X} 掉漆"]
assert len(_CHAT_FILLER) == len(_LOG_FILLER) == len(FILLERS) + 1
assert len(_CHAT_MENTION) == len(_LOG_MENTION) == len(MENTION)


def _fill_idx(text_id: str) -> int:
    return len(FILLERS) if text_id == "-1" else int(text_id)


def _chat_line(e, base) -> str:
    k = e.kind
    if k == "intro":
        return (f"（{base['scene']}。{base['chars']}都在，屋里有{base['o1']}和{base['o2']}。）\n"
                f"{e.actor}：{base['obj']}我先放{e.dst}里了啊。")
    if k == "leave":
        return f"{e.actor}：我出去取个快递。\n（{e.actor}离开了{base['scene']}）"
    if k == "stay":
        return f"{e.actor}：我就在这儿看着。\n（{e.actor}留在{base['scene']}里）"
    if k == "enter":
        return f"（{e.actor}回到了{base['scene']}）"
    if k == "idle":
        return f"（{e.actor}伸了个懒腰）"
    if k == "move":
        return f"{e.actor}：{base['obj']}挪一下。\n（{e.actor}把{base['obj']}从{e.src}拿出来，放进了{e.dst}）"
    if k == "msg":
        why = f"想逗逗{e.listener}，" if e.text_id == "lie" else ""
        return f"（{e.actor}{why}给{e.listener}发消息：「{base['obj']}在{e.claim}里。」）"
    if k == "recv":
        return f"（{e.actor}回复：「知道了。」）"
    if k == "miss":
        return f"（{e.actor}的手机没电了，没看到消息）"
    if k == "filler":
        if e.text_id.startswith("m"):
            return _CHAT_MENTION[int(e.text_id[1:])].format(**base, X=e.dst)
        return _CHAT_FILLER[_fill_idx(e.text_id)].format(**base)
    raise ValueError(f"chat 外壳不支持事件 {k}")


def _log_row(e, base) -> tuple[str, str, str]:
    """返回 (类别, 人物, 内容)。"""
    k, sc, obj = e.kind, base["scene"], base["obj"]
    if k == "intro":
        return ("物品登记", e.actor, f"{obj} 放入 {e.dst}（地点：{sc}｜在场：{base['chars']}｜其他容器：{base['o1']}、{base['o2']}）")
    if k == "leave":
        return ("门禁", e.actor, f"离开 {sc}")
    if k == "stay":
        return ("备注", e.actor, f"留在 {sc}")
    if k == "enter":
        return ("门禁", e.actor, f"进入 {sc}")
    if k == "idle":
        return ("备注", e.actor, "整理桌面")
    if k == "move":
        return ("物品登记", e.actor, f"{obj} 从 {e.src} 移至 {e.dst}")
    if k == "msg":
        return ("短信", e.actor, f"发给 {e.listener}：「{obj} 在 {e.claim}」")
    if k == "recv":
        return ("短信状态", e.actor, "已读并回复")
    if k == "miss":
        return ("短信状态", e.actor, "未读（手机没电）")
    if k == "filler":
        s = (_LOG_MENTION[int(e.text_id[1:])].format(**base, X=e.dst) if e.text_id.startswith("m")
             else _LOG_FILLER[_fill_idx(e.text_id)].format(**base))
        cat, rest = s.split("：", 1)
        who = base["B"] if base["B"] in rest else (base["C"] if base["C"] and base["C"] in rest else "—")
        return (cat, who, rest.replace(who + " ", "", 1) if who != "—" else rest)
    raise ValueError(f"log 外壳不支持事件 {k}")


def render_shell(shell: str, w: World, ctx: dict, start_min: int, gap: int) -> str:
    """ctx：o1/o2（开场提到的另两个容器）；start_min/gap：日志起始分钟与间隔（只影响外观）。"""
    A, B = w.chars[0], w.chars[1]
    C = w.chars[2] if len(w.chars) > 2 else ""
    chars = "、".join(w.chars)
    base = dict(A=A, B=B, C=C, obj=w.obj, scene=w.scene, chars=chars, **ctx)
    if shell == "chat":
        return "\n".join(_chat_line(e, base) for e in w.events)
    order = chronological(w.events)
    rows = []
    for rank, i in enumerate(order):
        m = start_min + rank * gap
        rows.append((f"{m // 60:02d}:{m % 60:02d}",) + _log_row(w.events[i], base))
    if shell == "log":
        return f"【{w.scene} 记录】\n" + "\n".join(f"{t} {cat}：{who} {what}".replace("— ", "") for t, cat, who, what in rows)
    if shell == "table":
        head = f"【{w.scene} 记录】\n| 时间 | 类别 | 人物 | 内容 |\n|---|---|---|---|\n"
        return head + "\n".join(f"| {t} | {cat} | {who} | {what} |" for t, cat, who, what in rows)
    raise ValueError(shell)
