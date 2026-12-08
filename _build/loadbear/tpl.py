"""exp019 · 模板、前言、渲染（全部原创中文）。模板正文不含人名池里的任何字，所以「两名对调」= 该句两个名字互换。"""
from __future__ import annotations

NAMES = ["阿福", "小翠", "秋菱", "大牛", "柳二", "杜三", "春桃", "石头", "阿九", "小满",
         "冬生", "喜鹊", "莲生", "阿蛮", "青禾", "宝珠"]
PLACES = ["茶楼", "柳林", "码头", "药铺", "渡口", "桥头", "竹林", "祠堂", "磨坊", "当铺", "酒肆", "古井", "染坊", "米行"]

PREAMBLE = (
    "规矩（故事里人人都懂）：\n"
    "一、「去碰头」就是照自己以为的碰头处去；「去堵某人」「去找某人」就是去自己以为那人会去的地方。"
    "下面列出的各人打算，大家都知道。\n"
    "二、有人私下告诉某人碰头在哪儿，听的人就照此改了看法——除非他那时认定说话的人是内鬼，那就当没听见。"
    "这只改听的人自己的看法。\n"
    "三、有人暗中看见某人动身，就晓得了那人此刻心里以为的去处（照那人的打算推），被看的人不知道有人在看——"
    "除非看的人那时认定被看的人是内鬼，那就当是做给人看的，什么也不信。\n"
    "四、有人私下说某某是内鬼，听的人就改认某某是内鬼——除非他那时认定说话的人自己就是内鬼，那就不理。起初谁也不疑谁。\n"
    "五、每人的看法以最后一次当真的消息为准；没听到、没看到的事一概不知。"
)

TELL = ["{s}悄悄告诉{h}：碰头改在{v}", "{h}从{s}那里私下听说，碰头改在了{v}", "{s}找到{h}，私下说碰头定在{v}"]
SEE_MEET = ["{o}暗中看见{a}动身去碰头，{a}没察觉", "{a}动身去碰头，躲在一旁的{o}都看在眼里",
            "{o}躲在暗处，瞧见{a}出门赴约，{a}并不知情"]
SEE_CHASE = ["{o}暗中看见{a}动身去堵{t}，{a}没察觉", "{a}动身去找{t}，躲在一旁的{o}都看在眼里",
             "{o}躲在暗处，瞧见{a}出门去寻{t}，{a}并不知情"]
ACCUSE = ["{s}私下对{h}说：{z}是内鬼", "{h}听{s}私下讲，{z}才是内鬼", "{s}拉住{h}，悄声说{z}是内鬼"]

POL_MEET = "{p}要去碰头"
POL_CHASE = "{p}一心要堵{t}"


def render_event(e, tgt):
    k, var = e["kind"], e["var"]
    if k == "tell":
        return TELL[var % len(TELL)].format(**e)
    if k == "see":
        t = tgt.get(e["a"])
        if t is None:
            return SEE_MEET[var % len(SEE_MEET)].format(**e)
        return SEE_CHASE[var % len(SEE_CHASE)].format(t=t, **e)
    if k == "accuse":
        return ACCUSE[var % len(ACCUSE)].format(**e)
    raise ValueError(k)


def render_story(cast, tgt, X, events, text_order, pol_order):
    """text_order：事件在文中出现的次序（下标列表）；挪后的句子写「回头说第d日」。"""
    lines = [PREAMBLE, "人物：" + "、".join(cast) + "。"]
    pols = []
    for p in pol_order:
        if p == X:
            continue
        t = tgt.get(p)
        pols.append(POL_MEET.format(p=p) if t is None else POL_CHASE.format(p=p, t=t))
    lines.append("各人的打算：" + "；".join(pols) + "。")
    seen_max = 0
    for i in text_order:
        d = i + 1
        body = render_event(events[i], tgt)
        if d < seen_max:
            lines.append(f"回头说第{d}日，{body}。")
        else:
            lines.append(f"第{d}日，{body}。")
        seen_max = max(seen_max, d)
    return "\n".join(lines)


def q_next(X, t, last):
    return f"第{last}日之后，{X}动身去堵{t}。照他那时的看法，他会往哪儿去？"


def q_why(X, P, last):
    return f"第{last}日之后，{X}动身去了{P}——他确实是冲那儿去的，不是做样子。他为什么去{P}？"


def why_option(chain, P):
    if len(chain) == 1:
        return f"他自己以为碰头在{P}"
    rest = chain[1:]
    return f"他要堵{rest[0]}：他以为" + "以为".join(rest) + f"以为碰头在{P}"
