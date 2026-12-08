"""捷径规则表（预登记）：只看字面、不追踪信念的作答策略。

每条规则输入一道题（story / question / options），输出一个选项。
模型须在同一批题上胜过其中最强的一条（判据见 内部设计稿）。
"""
from __future__ import annotations

import random
import re

_MOVE_RES = [
    re.compile(r"从(.+?)里拿出来，放进了(.+?)里"),
    re.compile(r"从(.+?)里取出.+?，转手放进了(.+?)里"),
    re.compile(r"从([^\s（）]+?)拿出来，放进了([^\s（）]+?)）"),  # 外壳：对话记录
    re.compile(r"从 (\S+) 移至 (\S+?)[ |\n]"),  # 外壳：日志 / 表格
]
_LEAVE_RE = r"(出门去|走出了|下楼去|离开)"
_CLAIM_RES = [re.compile(r"我放到(.+?)里了"), re.compile(r"「[^「」]+?在(.+?)里。」"),
              re.compile(r"「\S+ 在 (\S+?)」")]
_MISS = ("没看到", "未读")


def _claims(story):
    found = []
    for r in _CLAIM_RES:
        found += [(m.start(), m.group(1)) for m in r.finditer(story)]
    return [c for _, c in sorted(found)]


def _moves(story):
    found = []
    for r in _MOVE_RES:
        found += [(m.start(), m.group(1), m.group(2)) for m in r.finditer(story)]
    return [(s, d) for _, s, d in sorted(found)]


def _pos(story, opt, last=True):
    return story.rfind(opt) if last else story.find(opt)


def last_mentioned(it, rng):
    return max(it["options"], key=lambda o: _pos(it["story"], o))


def first_mentioned(it, rng):
    return min(it["options"], key=lambda o: (_pos(it["story"], o, last=False) % 10**6))


def reality(it, rng):
    mv = _moves(it["story"])
    d = mv[-1][1] if mv else None
    return d if d in it["options"] else rng.choice(it["options"])


def see_heuristic(it, rng):
    """「看见选新、没看见选旧」：目标角色有离场句 → 选第一次移动的来源，否则选最后去向。"""
    story, A = it["story"], it["target"]
    mv = _moves(story)
    left = re.search(re.escape(A) + r"[^。\n]*" + _LEAVE_RE, story) is not None
    if mv:
        cand = mv[0][0] if left else mv[-1][1]
        if cand in it["options"]:
            return cand
    return rng.choice(it["options"])


def msg_claim(it, rng):
    """有消息提到某个选项就选它，否则退回 see_heuristic。"""
    m = _claims(it["story"])
    for c in reversed(m):
        if c in it["options"]:
            return c
    return see_heuristic(it, rng)


def msg_received(it, rng):
    """有消息且没出现「没看到」就选消息里的位置，否则退回 see_heuristic（半个信念推理）。"""
    m = _claims(it["story"])
    if m and m[-1] in it["options"] and not any(w in it["story"] for w in _MISS):
        return m[-1]
    return see_heuristic(it, rng)


def cause_named(it, rng):
    """反事实题：选「因为……」原因句里提到的选项；其余题退回 last_mentioned。"""
    m = re.findall(r"因为([^，。]+)", it["story"])
    if it["question"].startswith("如果") and m:
        hits = [o for o in it["options"] if o in m[-1]]
        if len(hits) == 1:
            return hits[0]
    return last_mentioned(it, rng)


def last_sentence(it, rng):
    sents = [s for s in re.split(r"[。\n]", it["story"]) if s.strip()]
    for s in reversed(sents[-1:]):
        hits = [o for o in it["options"] if o in s]
        if hits:
            return hits[-1]
    return rng.choice(it["options"])


def first_option(it, rng):
    return it["options"][0]


RULES = {
    "last_mentioned": last_mentioned,
    "first_mentioned": first_mentioned,
    "reality": reality,
    "see_heuristic": see_heuristic,
    "msg_claim": msg_claim,
    "msg_received": msg_received,
    "cause_named": cause_named,
    "last_sentence": last_sentence,
    "first_option": first_option,
}
