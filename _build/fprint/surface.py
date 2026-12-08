"""exp021 · 表面策略（评审① P0-2、P1-1）。

进策略表的（选题时补进 pred）：
  SURF·最短   选项文字最短（并列均分）
  SURF·最长   选项文字最长
  SURF·首提及 故事里最早出现的选项（没有任何选项在故事里出现 → 不适用）
位置策略 POS·选项首个 / POS·第二个 / POS·末个 按呈现计算，见 classify.plans。

不进表、只用来检验分类器会不会被骗的「表外表面答题者」（recover.py 的 G4）：
  POS·中间       每次呈现答第 ⌊K/2⌋ 个
  位置先验       每个答题者抽一个位置偏好（Dirichlet(.5)），每次呈现按位置抽
  SURF·问句重叠   与问句共有字最多的选项
  SURF·末提及    故事里最晚出现的选项（与 F5·末个地名 / H-last 相近，表里没有的题型才算表外）
"""
from __future__ import annotations

IN_TABLE = ["POS·选项首个", "POS·第二个", "POS·末个", "SURF·最短", "SURF·最长", "SURF·首提及"]


def _arg(opts, key, best):
    vals = [key(o) for o in opts]
    v = best(vals)
    c = [o for o, x in zip(opts, vals) if x == v]
    if len(c) == len(opts):   # 全并列 = 不适用
        return None
    return {o: 1 / len(c) for o in c}


def first_mention(story, opts):
    pos = {o: story.find(o) for o in opts}
    hit = {o: p for o, p in pos.items() if p >= 0}
    if not hit:
        return None
    m = min(hit.values())
    c = [o for o, p in hit.items() if p == m]
    return {o: 1 / len(c) for o in c}


def last_mention(story, opts):
    pos = {o: story.rfind(o) for o in opts}
    hit = {o: p for o, p in pos.items() if p >= 0}
    if not hit:
        return None
    m = max(hit.values())
    c = [o for o, p in hit.items() if p == m]
    return {o: 1 / len(c) for o in c}


def q_overlap(question, opts):
    return _arg(opts, lambda o: len(set(o) & set(question)), max)


def add_surface(it):
    """把进表的表面策略补进 it['pred']（原地）。位置策略的 pred 留空（按呈现算）。"""
    O = it["options"]
    P = it["pred"]
    # 旧名统一：各题型的「选项首个」都叫 POS·选项首个
    if "F0·选项首个" in P:
        P["POS·选项首个"] = P.pop("F0·选项首个")
    P.setdefault("POS·选项首个", None)
    P["POS·第二个"] = None
    P["POS·末个"] = None
    P["SURF·最短"] = _arg(O, len, min)
    P["SURF·最长"] = _arg(O, len, max)
    P["SURF·首提及"] = first_mention(it["story"], O)
    # v2.1（首次 v2 恢复后，修订记录 R2）：候选覆盖 ≥ K−1 个选项的预测几乎不排除任何选项 → 该题不适用
    K = len(O)
    for s, d in P.items():
        if s != "TRUE" and d and K >= 3 and sum(1 for x in d.values() if x > 0) >= K - 1:
            P[s] = None
    return it
