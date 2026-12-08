"""exp011 提示词与解析（coordinating agent 批方案 A）：复制自 engine/slab_engine/implicit_runner.py 与 implicit_stats.py（engine 只读）。
与 exp010 的差别只有两处：说明里「（A 或 B）」→「（A、B、C 或 D）」；选项行由 2 行变 4 行。2 选项题（感知控制 pc）逐字用 exp010 原版。
解析同法扩展：只接受整体是单个字母，或「答案：X」固定格式；字母集合按该题选项数取前 k 个。"""
import re, unicodedata
from slab_engine import implicit_runner as RN

SYSTEM = RN.SYSTEM
USER4 = ("请阅读下面的材料，回答问题。只输出所选选项的字母（A、B、C 或 D），不要输出任何其他文字。\n\n"
         "【材料】\n{story}\n\n【问题】\n{question}\nA. {o0}\nB. {o1}\nC. {o2}\nD. {o3}\n\n你的答案（只写一个字母）：")
_orig_build = RN.build_prompt


def build_prompt(it):
    o = it["options"]
    if len(o) == 2:
        return _orig_build(it)
    assert len(o) == 4
    return SYSTEM, USER4.format(story=it["story"], question=it["question"], o0=o[0], o1=o[1], o2=o[2], o3=o[3])


def parse_answer(raw):
    """返回 0..3 / None；对 2 选项题，C/D 也会被解析出来，judge 按 gold_idx 比对（必错），另记「选项外」。"""
    t = unicodedata.normalize("NFKC", raw or "")
    t = re.sub(r"[*_`]", "", t).strip()
    m = re.fullmatch(r"[\s\W_]*([ABCD])[\s\W_]*", t) or re.fullmatch(r"(?:最终)?答案\s*[:：]\s*([ABCD])[\s\W_]*", t)
    return "ABCD".index(m.group(1)) if m else None


def install():
    RN.build_prompt = build_prompt
    RN.parse_answer = parse_answer
