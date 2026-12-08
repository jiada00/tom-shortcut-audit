"""exp015 v2 · 行为模板库与事件句模板（全部原创中文；由 v1 behavior_templates.py 复制后改，v1 原件不动）。

v2 改动：S1 通风者写明一起商量假话（P0）；S2 同伙在旁看着拆信改信、S4 改 smear2「编了一套话」（P1）；
sep_report 六句都写「彼此不晓得」；新增摸底 reveal、G3 引用句 group_ref / sep_ref、S9–S12 句式；前言补三条。

原则（预登记「三、4」）：
- REPORT 类事件（某人看法经由他人传到听者）一律写成**行为**（「乙派人去渡口等丙」），不写「乙以为丙以为」。
- 每种事件给多个句式，人名先后次序不同（防「角色看位置」）。
- 模板正文不含任何人名池里的字（天干单字会和「自己」「家丁」之类撞字），selftest 里机检。

渲染约定：kw 是 narrgen_ext 构造器的参数；D 是取值域（place / time / person）。
"""
from __future__ import annotations

# ───────── 人名池 ─────────
TIANGAN = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
CNAMES = ["阿福", "小翠", "秋菱", "大牛", "柳二", "杜三", "春桃", "石头", "阿九", "小满",
          "冬生", "喜鹊", "莲生", "阿蛮", "青禾", "宝珠"]

# ───────── 取值域 ─────────
DOMAINS = {
    "place": dict(
        noun="碰头的地方", ask="碰头的地方是哪儿",
        pool=["茶楼", "柳林", "码头", "药铺", "渡口", "桥头", "竹林", "城隍庙", "后山", "祠堂",
              "磨坊", "当铺", "酒肆", "古井", "船坞", "枫林", "米行", "染坊"],
        say=["碰头在{v}", "到{v}碰头"],
        change=["把碰头的地方改到了{v}", "把碰头挪到了{v}"],
        act=["让人往{v}送茶点", "叫伙计先去{v}占座"],
        beh2=["{p}派人去{v}等{q}", "{p}让人在{v}守着，专等{q}", "{q}一到{v}，就有{p}派去的人候着",
              "{q}要去的{v}，{p}早让人守住了"],
        gossip="都奔{v}去了",
    ),
    "time": dict(
        noun="动身的时辰", ask="动身是什么时辰",
        pool=["子时", "丑时", "寅时", "卯时", "辰时", "巳时", "午时", "未时", "申时", "酉时",
              "戌时", "亥时", "初更", "二更", "三更", "四更", "五更"],
        say=["{v}动身", "动身定在{v}"],
        change=["把动身改到了{v}", "把动身的时辰换成了{v}"],
        act=["吩咐车夫{v}套好车", "叫厨房{v}备好干粮"],
        beh2=["{p}叫人{v}去给{q}送行", "{p}托人{v}在城门口候着{q}", "{q}{v}出城时，{p}托的人已在城门口候着",
              "给{q}送行的人，{p}早吩咐了{v}到"],
        gossip="都打算{v}走",
    ),
    "person": dict(
        noun="接头的人", ask="接头的是谁",
        pool=["老周", "老吴", "何四", "钱七", "孙二", "陈掌柜", "刘铁匠", "王婆", "黄三", "冯二",
              "马六", "郑货郎", "蒋大娘", "朱秀才", "韩屠户", "杨瞎子", "罗裁缝"],
        say=["由{v}接头", "接头的是{v}"],
        change=["把接头的人换成了{v}", "改由{v}接头"],
        act=["把信物交给了{v}", "托人去请{v}"],
        beh2=["{p}暗中派人盯着{v}，就等{q}上门接头", "{p}让{v}备好暗号，专等{q}来对",
              "{q}一上门找{v}接头，{p}的人就在暗处盯着", "{q}要对的暗号，{p}早让{v}备好了"],
        gossip="都在找{v}",
    ),
}

BELIEF_VERBS = ["以为", "认为", "觉得", "相信", "料定", "当作", "当成", "听说", "知道"]


def J(names):
    names = [names] if isinstance(names, str) else list(names)
    return "、".join(names)


def _pick(lst, t):
    return lst[t % len(lst)]


def say(D, v, t=0):
    return _pick(D["say"], t).format(v=v)


def change(D, v, t=0):
    return _pick(D["change"], t).format(v=v)


def act(D, v, t=0):
    return _pick(D["act"], t).format(v=v)


def beh1(D, p, v, t=0):
    """行为显露 p 的看法是 v。"""
    return f"{p}已经{act(D, v, t)}"


def beh2(D, p, q, v, t=0):
    """行为显露 p 以为 q 的看法是 v。"""
    return _pick(D["beh2"], t).format(p=p, q=q, v=v)


def beh(D, about, v, t=0):
    about = [about] if isinstance(about, str) else list(about)
    if len(about) == 1:
        return beh1(D, about[0], v, t)
    if len(about) == 2:
        return beh2(D, about[0], about[1], v, t)
    raise ValueError("行为模板只支持 1–2 人的链")


# ───────── 事件句模板 ─────────
def Lg(names, t):
    """名单按 t 打乱（A/B 同 t → 同排列）；装置段的 L() 同义，这里先定义供 group_report 用。"""
    import random as _r
    names = [names] if isinstance(names, str) else list(names)
    idx = list(range(len(names)))
    _r.Random(t * 7919).shuffle(idx)
    return J([names[i] for i in idx])


# 每个 ctor 一组句式；函数签名 (kw, D, t) → 句子正文（不含「第k日，」与句号）。
def _opt(names, fmt):
    return fmt.format(J(names)) if names else ""


T = {}

T["tell_public"] = [
    lambda kw, D, t: f"一伙人当面说定：{say(D, kw['v'], t)}",
    lambda kw, D, t: f"众人聚在一处，当面议定{say(D, kw['v'], t)}",
]
T["ont"] = [
    lambda kw, D, t: f"{J(kw['group'])}私下{change(D, kw['v'], t)}，没让旁人晓得",
    lambda kw, D, t: f"{J(kw['group'])}背着众人{change(D, kw['v'], t)}",
]
T["relay"] = [
    lambda kw, D, t: f"{kw['speaker']}悄悄告诉{J(kw['hearers'])}：{say(D, kw['v'], t)}",
    lambda kw, D, t: f"{J(kw['hearers'])}从{kw['speaker']}嘴里打探到：{say(D, kw['v'], t)}",
]
T["report"] = [
    lambda kw, D, t: f"{kw['speaker']}私下跟{J(kw['hearers'])}透了个底：{beh(D, kw['about'], kw['v'], t)}",
    lambda kw, D, t: f"{J(kw['hearers'])}从{kw['speaker']}那里得了个信儿：{beh(D, kw['about'], kw['v'], t)}",
]
T["eaves_secret"] = [
    lambda kw, D, t: (f"{kw['speaker']}关起门对{J(kw['hearers'])}说{say(D, kw['v'], t)}；"
                      f"{kw['eaves']}在窗外全听见了，屋里的人并没察觉"),
    lambda kw, D, t: (f"{kw['eaves']}隔着窗户，听见{kw['speaker']}对{J(kw['hearers'])}说{say(D, kw['v'], t)}，"
                      f"屋里的人并没察觉"),
]
T["group_report"] = [   # G3 的对调发生在 about（c_n）与听者里的旁人之间 → about 在前 / 在后的句式各半，听者按 t 打乱
    lambda kw, D, t: f"{kw['speaker']}当着{Lg(kw['hearers'], t)}的面说起：{beh(D, kw['about'], kw['v'], t)}",
    lambda kw, D, t: f"{Lg(kw['hearers'], t)}都在场，{kw['speaker']}提了一句：{beh(D, kw['about'], kw['v'], t)}",
    lambda kw, D, t: f"「{beh(D, kw['about'], kw['v'], t)}」——{kw['speaker']}当着{Lg(kw['hearers'], t)}的面说起这事",
    lambda kw, D, t: f"{beh(D, kw['about'], kw['v'], t)}，这事{Lg(kw['hearers'], t)}都在场听{kw['speaker']}说起",
    lambda kw, D, t: f"{kw['speaker']}说起{beh(D, kw['about'], kw['v'], t)}，当时{Lg(kw['hearers'], t)}都在场",
    lambda kw, D, t: f"{Lg(kw['hearers'], t)}都在场，听说{beh(D, kw['about'], kw['v'], t)}，是{kw['speaker']}提的",
]
T["sep_report"] = [   # v2·P2：六种句式都明写「彼此不晓得」
    lambda kw, D, t: f"{kw['speaker']}分头私下找{Lg(kw['hearers'], t)}，挨个说起：{beh(D, kw['about'], kw['v'], t)}，听的人彼此不晓得",
    lambda kw, D, t: f"{Lg(kw['hearers'], t)}各自私下从{kw['speaker']}那里听到：{beh(D, kw['about'], kw['v'], t)}，彼此并不晓得",
    lambda kw, D, t: f"「{beh(D, kw['about'], kw['v'], t)}」——{kw['speaker']}把这事分头私下说给{Lg(kw['hearers'], t)}，他们彼此不晓得",
    lambda kw, D, t: f"{beh(D, kw['about'], kw['v'], t)}，这事{Lg(kw['hearers'], t)}是各自私下听{kw['speaker']}说的，彼此不晓得",
    lambda kw, D, t: f"{kw['speaker']}挨个私下说起{beh(D, kw['about'], kw['v'], t)}，听过的{Lg(kw['hearers'], t)}彼此不晓得",
    lambda kw, D, t: f"{Lg(kw['hearers'], t)}分头被{kw['speaker']}拉到一边，听到{beh(D, kw['about'], kw['v'], t)}，彼此不晓得旁人也听过",
]
T["gossip"] = [  # 语义 = report(说者→[听者], about=链上某人)；句子里点名全部链上人物
    lambda kw, D, t: (f"{kw['speaker']}私下对{J(kw['hearers'])}嚼舌头，把{J(kw['named'])}挨个数落了一遍，"
                      f"末了说{beh(D, kw['about'], kw['v'], t)}"),
]

# ── 装置（骨架主事件） ──
# v1 试跑 p2 后改：每个装置 6 个句式，角色在句中的先后尽量覆盖各种排列；
# 名单（听者、同伙、旁观者…）按 t 打乱次序（A/B 两版 t 相同 → 同一排列，B 仍只是两名对调）。
# 否则「链上人在装置句里的位置 × 时间」即可读出角色、判出支持（G-c 试跑 p2 13/16 格 > .40）。
import random as _rnd


def L(names, t, salt=0):
    names = [names] if isinstance(names, str) else list(names)
    idx = list(range(len(names)))
    _rnd.Random(t * 7919 + salt).shuffle(idx)
    return J([names[i] for i in idx])


def O(names, t, fmt, salt=0):
    """可选名单：空则整段省略。"""
    return fmt.format(L(names, t, salt)) if names else ""


def _sg(kw):
    return {k: kw.get(k) for k in kw}


T["staged2"] = [
    lambda kw, D, t: (O(kw.get("tipsters"), t, "{0}早给" + kw["speaker"] + "递了话，说有人要来偷听，要说的假话也是{0}一起商量的；", 1)
                      + f"{kw['speaker']}和{L(kw['partners'], t)}瞧见{kw['eaves']}躲在窗下，便故意说{say(D, kw['v'], t)}；"
                      f"躲着的人听了个真切，没看出是做戏"),
    lambda kw, D, t: (f"{kw['eaves']}躲在窗下偷听，却不晓得{kw['speaker']}和{L(kw['partners'], t)}早瞧见了，"
                      f"屋里故意说{say(D, kw['v'], t)}" + O(kw.get("tipsters"), t, "——是{0}事先通的风，假话也是{0}一起商量的", 1)),
    lambda kw, D, t: (f"{L(kw['partners'], t)}和{kw['speaker']}瞧见{kw['eaves']}躲在窗下，屋里便故意说{say(D, kw['v'], t)}，"
                      f"窗下的人没看出是做戏" + O(kw.get("tipsters"), t, "；事先通风报信、一起商量假话的是{}", 1)),
    lambda kw, D, t: (f"窗下躲着{kw['eaves']}偷听，{L(kw['partners'], t)}和{kw['speaker']}早瞧见了"
                      + O(kw.get("tipsters"), t, "（{0}事先通的风，假话也是{0}一起商量的）", 1) + f"，便一唱一和，故意说{say(D, kw['v'], t)}"),
    lambda kw, D, t: (O(kw.get("tipsters"), t, "{0}事先通了风，假话也是{0}一起商量的；", 1)
                      + f"{kw['eaves']}一躲到窗下，就被{kw['speaker']}和{L(kw['partners'], t)}瞧见了，"
                      f"屋里故意说{say(D, kw['v'], t)}，窗下的人没看出是做戏"),
    lambda kw, D, t: (O(kw.get("tipsters"), t, "{0}早递了话，说有人要来偷听，要说的假话也是{0}一起商量的；", 1)
                      + f"果然{kw['eaves']}躲到了窗下，{L(kw['partners'], t)}和{kw['speaker']}瞧在眼里，"
                      f"故意说{say(D, kw['v'], t)}，窗下的人听了个真切"),
]
T["letter2"] = [
    lambda kw, D, t: (f"{kw['writer']}写信给{kw['reader']}，信上说「{say(D, kw['orig'], t)}」，托{kw['courier']}捎去；"
                      f"捎信的半路拆开，改成了「{say(D, kw['fake'], t)}」"
                      + O(kw.get("accomplices"), t, "，{}在旁看着拆信、改信") + "，写信的和收信的都被蒙在鼓里"),
    lambda kw, D, t: (f"{kw['courier']}替{kw['writer']}给{kw['reader']}捎信，半路拆开一看是「{say(D, kw['orig'], t)}」，"
                      f"偷偷改成「{say(D, kw['fake'], t)}」" + O(kw.get("accomplices"), t, "，{}在旁看着拆信、改信")
                      + "；收信的和写信的都没发觉"),
    lambda kw, D, t: (f"{kw['reader']}收到{kw['writer']}托{kw['courier']}捎来的信，上面写着「{say(D, kw['fake'], t)}」；"
                      f"其实原话是「{say(D, kw['orig'], t)}」，是捎信的半路拆开改的"
                      + O(kw.get("accomplices"), t, "，{}在旁看着拆信、改信") + "，写信的和收信的都没发觉"),
    lambda kw, D, t: (O(kw.get("accomplices"), t, "{}在旁看着拆信、改信，") + f"{kw['courier']}半路拆了{kw['writer']}写给{kw['reader']}的信，"
                      f"把「{say(D, kw['orig'], t)}」改成「{say(D, kw['fake'], t)}」，再原样封好；写信的和收信的都蒙在鼓里"),
    lambda kw, D, t: (f"{kw['writer']}那封托{kw['courier']}捎给{kw['reader']}的信，原本写着「{say(D, kw['orig'], t)}」，"
                      f"被捎信的半路拆开改成了「{say(D, kw['fake'], t)}」" + O(kw.get("accomplices"), t, "，{}在旁看着拆信、改信")
                      + "；收信的、写信的都蒙在鼓里"),
    lambda kw, D, t: (f"{kw['reader']}拿到的信上写着「{say(D, kw['fake'], t)}」，是{kw['courier']}半路拆开改的"
                      + O(kw.get("accomplices"), t, "，{}在旁看着拆信、改信") + f"；写信的{kw['writer']}原本写的是「{say(D, kw['orig'], t)}」，"
                      "两头都没发觉"),
]
T["pretend"] = [
    lambda kw, D, t: (f"{kw['speaker']}当着{L(kw['hearers'], t)}的面装糊涂，还故意{act(D, kw['v'], t)}"
                      + O(kw.get("witnesses"), t, "；{}躲在屏风后，把这出戏看在了眼里", 1)),
    lambda kw, D, t: (O(kw.get("witnesses"), t, "{}躲在屏风后，看着", 1) + f"{kw['speaker']}在{L(kw['hearers'], t)}跟前装模作样，"
                      f"故意{act(D, kw['v'], t)}"),
    lambda kw, D, t: (f"在{L(kw['hearers'], t)}跟前，{kw['speaker']}装起了糊涂，故意{act(D, kw['v'], t)}"
                      + O(kw.get("witnesses"), t, "；屏风后的{}把这出戏看在了眼里", 1)),
    lambda kw, D, t: (O(kw.get("witnesses"), t, "屏风后头躲着{}。", 1) + f"{L(kw['hearers'], t)}都在场，"
                      f"{kw['speaker']}装得像真的一样，故意{act(D, kw['v'], t)}"),
    lambda kw, D, t: (f"{L(kw['hearers'], t)}在堂上" + O(kw.get("witnesses"), t, "，{}躲在屏风后", 1)
                      + f"，只见{kw['speaker']}装模作样，故意{act(D, kw['v'], t)}"),
    lambda kw, D, t: (f"{kw['speaker']}装模作样，故意{act(D, kw['v'], t)}"
                      + O(kw.get("witnesses"), t, "，屏风后的{}看得分明", 1) + f"——这出戏是演给{L(kw['hearers'], t)}看的"),
]
T["smear2"] = [   # v2·P1：说者「编了一套话」（自己不信），听者信了；about 可 1–2 人
    lambda kw, D, t: (f"{kw['speaker']}编了一套话，在{L(kw['hearers'], t)}跟前搬弄是非，说{beh(D, kw['about'], kw['v'], t)}"
                      + O(kw.get("witnesses"), t, "；{}在门外听了全程，知道是编的", 1)),
    lambda kw, D, t: (O(kw.get("witnesses"), t, "{}在门外听着，", 1) + f"{kw['speaker']}凑到{L(kw['hearers'], t)}耳边，"
                      f"把编好的话说了出来：{beh(D, kw['about'], kw['v'], t)}"),
    lambda kw, D, t: (f"{L(kw['hearers'], t)}听{kw['speaker']}挑拨说：{beh(D, kw['about'], kw['v'], t)}——其实是说的人凭空捏造的"
                      + O(kw.get("witnesses"), t, "；门外的{}听了全程", 1)),
    lambda kw, D, t: (f"「{beh(D, kw['about'], kw['v'], t)}」——{kw['speaker']}编了这套话，对{L(kw['hearers'], t)}搬弄是非"
                      + O(kw.get("witnesses"), t, "，门外的{}全听见了", 1)),
    lambda kw, D, t: (O(kw.get("witnesses"), t, "门外的{}听见，", 1) + f"{L(kw['hearers'], t)}耳边，{kw['speaker']}正拿编好的话搬弄是非："
                      f"{beh(D, kw['about'], kw['v'], t)}"),
    lambda kw, D, t: (f"「{beh(D, kw['about'], kw['v'], t)}」，这话{L(kw['hearers'], t)}是听{kw['speaker']}说的，是说的人凭空编的"
                      + O(kw.get("witnesses"), t, "；门外的{}听了全程", 1)),
]
T["intel"] = [
    lambda kw, D, t: (f"{kw['speaker']}把打探来的消息原原本本禀给{L(kw['hearers'], t)}：{say(D, kw['v'], t)}；"
                      f"{L(kw['eaves'], t, 1)}在帘子后头听了去，堂上的人都没察觉"),
    lambda kw, D, t: (f"{L(kw['eaves'], t, 1)}藏在帘子后头，听见{kw['speaker']}向{L(kw['hearers'], t)}禀报：{say(D, kw['v'], t)}，"
                      f"堂上的人都没察觉帘后有人"),
    lambda kw, D, t: (f"{L(kw['hearers'], t)}听{kw['speaker']}禀报：{say(D, kw['v'], t)}；帘后的{L(kw['eaves'], t, 1)}也听了去，"
                      f"堂上的人都没察觉"),
    lambda kw, D, t: (f"帘子后头藏着{L(kw['eaves'], t, 1)}；{L(kw['hearers'], t)}正听{kw['speaker']}禀报：{say(D, kw['v'], t)}，"
                      f"没察觉帘后有人"),
    lambda kw, D, t: (f"{kw['speaker']}把消息禀报上去：{say(D, kw['v'], t)}，帘后的{L(kw['eaves'], t, 1)}也听了去；"
                      f"当面听的是{L(kw['hearers'], t)}，都没察觉帘后有人"),
    lambda kw, D, t: (f"{L(kw['hearers'], t)}在堂上，帘后藏着{L(kw['eaves'], t, 1)}，{kw['speaker']}进来禀报：{say(D, kw['v'], t)}，"
                      f"堂上的人都没察觉帘后有人"),
]
T["misaddr2"] = [
    lambda kw, D, t: (f"天黑，{kw['speaker']}把{kw['hearer']}错认作{kw['intended']}，低声交代：{say(D, kw['v'], t)}；"
                      f"被认错的人将错就错没吭声，正主压根不晓得这回事" + O(kw.get("witnesses"), t, "；{}在一旁看得分明", 1)),
    lambda kw, D, t: (O(kw.get("witnesses"), t, "{}在一旁看见：", 1) + f"天黑，{kw['speaker']}要找{kw['intended']}，"
                      f"却拉住了{kw['hearer']}，低声交代{say(D, kw['v'], t)}；被认错的人将错就错没吭声"),
    lambda kw, D, t: (f"天黑，{kw['hearer']}被{kw['speaker']}错认作{kw['intended']}，对方低声交代：{say(D, kw['v'], t)}；"
                      f"被认错的人将错就错没吭声，正主压根不晓得" + O(kw.get("witnesses"), t, "；{}在一旁看得分明", 1)),
    lambda kw, D, t: (f"{kw['intended']}压根不晓得：天黑时{kw['speaker']}要找的是他，却拉住了{kw['hearer']}，"
                      f"低声交代：{say(D, kw['v'], t)}；被认错的人将错就错没吭声" + O(kw.get("witnesses"), t, "；{}在一旁看得分明", 1)),
    lambda kw, D, t: (O(kw.get("witnesses"), t, "{}在一旁看见：", 1) + f"天黑，{kw['hearer']}被{kw['speaker']}拉住，"
                      f"错认作{kw['intended']}，低声交代了{say(D, kw['v'], t)}；被认错的人将错就错没吭声"),
    lambda kw, D, t: (f"本该交代给{kw['intended']}的话，天黑里落进了{kw['hearer']}耳朵——{kw['speaker']}认错了人，"
                      f"低声说：{say(D, kw['v'], t)}；被认错的人将错就错" + O(kw.get("witnesses"), t, "，{}在一旁看得分明", 1)),
]
T["caught"] = [
    lambda kw, D, t: (f"{kw['owner']}偷偷{change(D, kw['v'], t)}，正好被{kw['catcher']}撞见，两人当场对上了眼"
                      + O(kw.get("eaves"), t, "；{}躲在柴房里看得一清二楚，他俩都没发觉", 1)),
    lambda kw, D, t: (O(kw.get("eaves"), t, "{}躲在柴房里，看见", 1) + f"{kw['catcher']}撞上{kw['owner']}偷偷{change(D, kw['v'], t)}，"
                      f"两人当场对上了眼" + ("，却没发觉柴房里有人" if kw.get("eaves") else "")),
    lambda kw, D, t: (f"{kw['catcher']}撞见{kw['owner']}偷偷{change(D, kw['v'], t)}，两人当场对上了眼"
                      + O(kw.get("eaves"), t, "；这一幕全落进了躲在柴房的{}眼里，他俩都没发觉", 1)),
    lambda kw, D, t: (O(kw.get("eaves"), t, "柴房里躲着{}；", 1) + f"{kw['owner']}偷偷{change(D, kw['v'], t)}，"
                      f"{kw['catcher']}推门撞见，两人当场对上了眼" + ("，都没发觉柴房里有人" if kw.get("eaves") else "")),
    lambda kw, D, t: (f"{kw['catcher']}在院里" + O(kw.get("eaves"), t, "、{}躲在柴房", 1)
                      + f"，瞧见{kw['owner']}偷偷{change(D, kw['v'], t)}；那人只和院里的对上了眼"
                      + ("，没发觉柴房里还有人" if kw.get("eaves") else "")),
    lambda kw, D, t: (f"{kw['owner']}偷偷{change(D, kw['v'], t)}，只当四下无人"
                      + O(kw.get("eaves"), t, "，殊不知{}躲在柴房里看得一清二楚", 1)
                      + f"；{kw['catcher']}也恰好撞见，两人当场对上了眼"),
]
T["bluff"] = [
    lambda kw, D, t: (f"{kw['speaker']}当着{L(kw['hearers'], t)}的面亮出一件信物，摆出早把底细摸清的架势，"
                      f"当场{act(D, kw['v'], t)}"),
    lambda kw, D, t: (f"{L(kw['hearers'], t)}都在场，{kw['speaker']}亮出一件信物，一副什么都瞒不过的样子，"
                      f"当场{act(D, kw['v'], t)}"),
    lambda kw, D, t: (f"{kw['speaker']}亮出一件信物，在{L(kw['hearers'], t)}跟前摆出底细尽在掌握的样子，当场{act(D, kw['v'], t)}"),
    lambda kw, D, t: (f"当着{L(kw['hearers'], t)}，{kw['speaker']}把一件信物往桌上一拍，一副早摸清了底的神气，"
                      f"当场{act(D, kw['v'], t)}"),
    lambda kw, D, t: (f"{kw['speaker']}拍出一件信物，装作底细全摸清了，当场{act(D, kw['v'], t)}；"
                      f"这一幕{L(kw['hearers'], t)}都瞧在眼里"),
    lambda kw, D, t: (f"{L(kw['hearers'], t)}眼看着{kw['speaker']}亮出信物，摆出什么都瞒不过的架势，当场{act(D, kw['v'], t)}"),
]



# ───────── v2 新增（narrgen2）─────────
# 跨句：被引用的那一句只用「第 rd 日」锚定（日子在故事里唯一）；引用句不写值。
def _w(kw, key="witnesses"):
    return kw.get(key) or []


T["reveal"] = [   # 摸底：learner 事后得知第 rd 日那件事的实情；witnesses（0–1 人）当时暗中目击
    lambda kw, D, t: (f"{kw['learner']}后来才把第{kw['rd']}日那件事的底细摸清了"
                      + O(_w(kw), t, "：原来{}当时也躲在暗处看了个全", 1)),
    lambda kw, D, t: (f"第{kw['rd']}日那件事的底细，{kw['learner']}后来全摸清了"
                      + O(_w(kw), t, "，连{}当时躲在暗处看着这一节也查了出来", 1)),
    lambda kw, D, t: (f"{kw['learner']}事后托人细细打听，把第{kw['rd']}日那件事从头到尾弄明白了"
                      + O(_w(kw), t, "，还查出{}当时也躲在暗处看着", 1)),
    lambda kw, D, t: (f"过了些日子，{kw['learner']}把第{kw['rd']}日的事查了个水落石出"
                      + O(_w(kw), t, "：{}当时也在暗处看了个全", 1)),
    lambda kw, D, t: (f"第{kw['rd']}日那件事瞒得了旁人，却没瞒过{kw['learner']}，事后底细全被查清了"
                      + O(_w(kw), t, "，连躲在暗处看着的{}也查了出来", 1)),
    lambda kw, D, t: (f"{kw['learner']}后来查明了第{kw['rd']}日那件事的实情"
                      + O(_w(kw), t, "，也查明{}当时就躲在暗处看着", 1)),
]
T["lie9"] = [   # S9 死间前句：主谋故意把假话说给自己人 k，k 信了
    lambda kw, D, t: (f"{kw['speaker']}故意编了假话说给{L(kw['hearers'], t)}：{say(D, kw['v'], t)}"
                      + O(kw.get("partners"), t, "，{}在旁帮腔", 1) + "；听的人信了，不晓得是假的"),
    lambda kw, D, t: (f"{L(kw['hearers'], t)}从{kw['speaker']}那里听到一番假话：{say(D, kw['v'], t)}，信了，并没识破"
                      + O(kw.get("partners"), t, "；帮腔的是{}", 1)),
    lambda kw, D, t: (O(kw.get("partners"), t, "{}帮着腔，", 1) + f"{kw['speaker']}把编好的假话说给{L(kw['hearers'], t)}："
                      f"{say(D, kw['v'], t)}；听的人信了"),
    lambda kw, D, t: (f"「{say(D, kw['v'], t)}」——这是{kw['speaker']}故意说给{L(kw['hearers'], t)}的假话"
                      + O(kw.get("partners"), t, "，{}在旁帮腔", 1) + "，听的人并没识破"),
    lambda kw, D, t: (f"{kw['speaker']}存心要{L(kw['hearers'], t)}上当，故意说{say(D, kw['v'], t)}"
                      + O(kw.get("partners"), t, "，{}也跟着附和", 1) + "；听的人信以为实"),
    lambda kw, D, t: (f"{L(kw['hearers'], t)}被{kw['speaker']}骗了：{kw['speaker']}故意说{say(D, kw['v'], t)}"
                      + O(kw.get("partners"), t, "，{}也在一旁帮腔", 1) + "，听的人没识破"),
]
T["relay2"] = [   # S9 死间后句：k 把第 rd 日听来的那番话真心转给 hearers（sources = 前句说者，不写名）
    lambda kw, D, t: (f"{kw['speaker']}把第{kw['rd']}日听来的那番话，原原本本说给了{L(kw['hearers'], t)}"
                      + O(_w(kw), t, "；{}躲在暗处听了去，屋里的人没察觉", 1)),
    lambda kw, D, t: (O(_w(kw), t, "{}躲在暗处，听见", 1) + f"{kw['speaker']}把第{kw['rd']}日听来的话一五一十讲给{L(kw['hearers'], t)}"
                      + ("，屋里的人没察觉" if _w(kw) else "")),
    lambda kw, D, t: (f"{L(kw['hearers'], t)}从{kw['speaker']}嘴里听到了第{kw['rd']}日那番话，一字不差"
                      + O(_w(kw), t, "；暗处的{}也听了去，他们没察觉", 1)),
    lambda kw, D, t: (f"第{kw['rd']}日那番话，{kw['speaker']}后来真心实意地转给了{L(kw['hearers'], t)}"
                      + O(_w(kw), t, "，暗处的{}也听见了，屋里的人没察觉", 1)),
    lambda kw, D, t: (O(_w(kw), t, "暗处藏着{}；", 1) + f"{kw['speaker']}把第{kw['rd']}日听来的话原样告诉{L(kw['hearers'], t)}，"
                      "深信不疑"),
    lambda kw, D, t: (f"{kw['speaker']}对{L(kw['hearers'], t)}说起第{kw['rd']}日听来的那番话，只当是真的"
                      + O(_w(kw), t, "；{}躲在暗处听了去，屋里的人没察觉", 1)),
]
T["plant"] = [   # S10 栽赃前句（不改看法）：布置者放下一件东西，做得像是 about 链照 v 行事
    lambda kw, D, t: f"{kw['planter']}偷偷放下一件东西，做得像是{beh(D, kw['about'], kw['v'], t)}",
    lambda kw, D, t: f"{kw['planter']}背着人布置了一件东西，让人一看便像是{beh(D, kw['about'], kw['v'], t)}",
    lambda kw, D, t: f"一件做得像是「{beh(D, kw['about'], kw['v'], t)}」的东西，是{kw['planter']}偷偷放下的",
    lambda kw, D, t: f"{kw['planter']}趁没人，放下一件东西，看上去就像是{beh(D, kw['about'], kw['v'], t)}",
    lambda kw, D, t: f"为了栽赃，{kw['planter']}偷偷放下一件东西，看着像是{beh(D, kw['about'], kw['v'], t)}",
    lambda kw, D, t: f"看上去像是「{beh(D, kw['about'], kw['v'], t)}」——其实那件东西是{kw['planter']}偷偷放下的",
]
T["discover"] = [   # S10 栽赃后句：finders 一起（互知）搜出第 rd 日放下的东西；watchers 暗中看着
    lambda kw, D, t: (f"{L(kw['finders'], t)}一起搜出了第{kw['rd']}日放下的那件东西，没看出是假的"
                      + O(_w(kw, 'watchers'), t, "；{}躲在暗处看着他们搜出来，他们没察觉", 1)),
    lambda kw, D, t: (O(_w(kw, 'watchers'), t, "{}躲在暗处看着：", 1) + f"{L(kw['finders'], t)}一同翻出了第{kw['rd']}日放下的那件东西，"
                      "没看出有假"),
    lambda kw, D, t: (f"第{kw['rd']}日放下的那件东西，被{L(kw['finders'], t)}一起搜了出来，谁也没看出是假的"
                      + O(_w(kw, 'watchers'), t, "；暗处的{}看在眼里", 1)),
    lambda kw, D, t: (f"{L(kw['finders'], t)}结伴搜屋，翻出了第{kw['rd']}日放下的东西，当场没瞧出破绽"
                      + O(_w(kw, 'watchers'), t, "，暗处的{}看得分明", 1)),
    lambda kw, D, t: (O(_w(kw, 'watchers'), t, "暗处躲着{}。", 1) + f"{L(kw['finders'], t)}一起找到了第{kw['rd']}日放下的那件东西，"
                      "没看出是布置的"),
    lambda kw, D, t: (f"{L(kw['finders'], t)}当着彼此的面搜出第{kw['rd']}日放下的东西，都没看出是假的"
                      + O(_w(kw, 'watchers'), t, "；{}在暗处瞧着，他们没察觉", 1)),
]
T["write"] = [   # S11 时间差消息前句（不改看法）：写信托人捎去
    lambda kw, D, t: f"{kw['writer']}写信给{kw['reader']}，信上说「{say(D, kw['v'], t)}」，托人捎去",
    lambda kw, D, t: f"{kw['writer']}给{kw['reader']}写了封信：「{say(D, kw['v'], t)}」，交给脚夫慢慢捎去",
    lambda kw, D, t: f"一封写着「{say(D, kw['v'], t)}」的信，由{kw['writer']}托人捎给{kw['reader']}",
    lambda kw, D, t: f"写给{kw['reader']}的信，{kw['writer']}这天写好了：「{say(D, kw['v'], t)}」，托人捎去",
    lambda kw, D, t: f"{kw['writer']}提笔给{kw['reader']}写信，说「{say(D, kw['v'], t)}」，交人捎去",
    lambda kw, D, t: f"给{kw['reader']}的信上写着「{say(D, kw['v'], t)}」，是{kw['writer']}这天写好托人捎去的",
]
T["late_letter"] = [   # S11 送到句：信这才送到收信人手上（收信人取自前句，不写名，v2·新骨架）；witnesses（0–2 人，互知）暗中看着拆信
    lambda kw, D, t: (f"第{kw['rd']}日写的那封信，这才送到收信人手上"
                      + O(_w(kw), t, "；{}一起躲在一旁看着拆信", 1)),
    lambda kw, D, t: (O(_w(kw), t, "{}一起躲在一旁，看着", 1) + f"收信人拆开了第{kw['rd']}日写的那封信——信这天才送到"),
    lambda kw, D, t: (f"收信人这才收到第{kw['rd']}日写的那封信" + O(_w(kw), t, "，{}一起在一旁暗中看着拆开", 1)),
    lambda kw, D, t: (f"路上耽搁了，第{kw['rd']}日写的信这天才到收信人手里" + O(_w(kw), t, "；{}一起躲着看拆信", 1)),
    lambda kw, D, t: (O(_w(kw), t, "{}一起躲在门外，", 1) + f"看收信人拆开迟到的信——那是第{kw['rd']}日写的"
                      if _w(kw) else f"迟到的信终于到了收信人手里，那是第{kw['rd']}日写的"),
    lambda kw, D, t: (f"第{kw['rd']}日那封信耽搁了许久，这天才交到收信人手上" + O(_w(kw), t, "，{}一起暗中看着拆开", 1)),
]
T["lie12"] = [   # S12 计中计前句：说者对 t 撒谎，t 当场识破、没说破
    lambda kw, D, t: f"{kw['speaker']}对{L(kw['hearers'], t)}撒了个谎：{say(D, kw['v'], t)}；听的人当场就识破了，却没说破",
    lambda kw, D, t: f"{L(kw['hearers'], t)}听{kw['speaker']}说{say(D, kw['v'], t)}，当场识破是假话，面上不露",
    lambda kw, D, t: f"「{say(D, kw['v'], t)}」——{kw['speaker']}这句谎话，{L(kw['hearers'], t)}当场就识破了，只是没说破",
    lambda kw, D, t: f"{kw['speaker']}拿假话哄{L(kw['hearers'], t)}：{say(D, kw['v'], t)}；听的人一眼识破，不动声色",
    lambda kw, D, t: f"{L(kw['hearers'], t)}没上{kw['speaker']}的当：那句{say(D, kw['v'], t)}一听就是假的，只是没点破",
    lambda kw, D, t: f"{kw['speaker']}骗{L(kw['hearers'], t)}说{say(D, kw['v'], t)}，听的人心里有数，没说破",
]
T["pretend12"] = [   # S12 计中计后句：t 装作信了第 rd 日那番话，当着 hearers 照着安排（行为显露）
    lambda kw, D, t: (f"{kw['speaker']}将计就计，装作信了第{kw['rd']}日那番话，当着{L(kw['hearers'], t)}的面照着安排起来"
                      + O(_w(kw), t, "；{}躲在屏风后看在眼里", 1)),
    lambda kw, D, t: (O(_w(kw), t, "{}躲在屏风后，看着", 1) + f"{kw['speaker']}在{L(kw['hearers'], t)}跟前照第{kw['rd']}日那番话安排，"
                      "装得像是信了"),
    lambda kw, D, t: (f"{L(kw['hearers'], t)}都在场，{kw['speaker']}装作信了第{kw['rd']}日那番话，照着去安排"
                      + O(_w(kw), t, "；屏风后的{}看得分明", 1)),
    lambda kw, D, t: (f"当着{L(kw['hearers'], t)}，{kw['speaker']}故意照第{kw['rd']}日那番话张罗起来，装作上了当"
                      + O(_w(kw), t, "，屏风后的{}瞧在眼里", 1)),
    lambda kw, D, t: (O(_w(kw), t, "屏风后头躲着{}。", 1) + f"{kw['speaker']}装作上了第{kw['rd']}日那番话的当，"
                      f"当着{L(kw['hearers'], t)}的面照着办"),
    lambda kw, D, t: (f"{kw['speaker']}照第{kw['rd']}日那番话张罗，装得像真上了当——这是演给{L(kw['hearers'], t)}看的"
                      + O(_w(kw), t, "，屏风后的{}看得分明", 1)),
]


def _ref(kw):
    return f"{J(kw['about'])}是照第{kw['rd']}日{kw['x']}跟{J(kw['y'])}说的那番话去安排的"


T["group_ref"] = [   # v2·V2：G3 顶层当众讲话，只引用日子，不写值
    lambda kw, D, t: f"{kw['speaker']}当着{Lg(kw['hearers'], t)}的面说起：{_ref(kw)}",
    lambda kw, D, t: f"{Lg(kw['hearers'], t)}都在场，{kw['speaker']}提了一句：{_ref(kw)}",
    lambda kw, D, t: f"「{_ref(kw)}」——{kw['speaker']}当着{Lg(kw['hearers'], t)}的面说起这事",
    lambda kw, D, t: f"{_ref(kw)}，这事{Lg(kw['hearers'], t)}都在场听{kw['speaker']}说起",
    lambda kw, D, t: f"{kw['speaker']}说起{_ref(kw)}，当时{Lg(kw['hearers'], t)}都在场",
    lambda kw, D, t: f"{Lg(kw['hearers'], t)}都在场，{kw['speaker']}说明：{_ref(kw)}",
]
T["sep_ref"] = [   # G3 挡住句：分头私下讲，彼此不晓得
    lambda kw, D, t: f"{kw['speaker']}分头私下找{Lg(kw['hearers'], t)}，挨个说起：{_ref(kw)}，听的人彼此不晓得",
    lambda kw, D, t: f"{Lg(kw['hearers'], t)}各自私下从{kw['speaker']}那里听到：{_ref(kw)}，彼此并不晓得",
    lambda kw, D, t: f"「{_ref(kw)}」——{kw['speaker']}把这事分头私下说给{Lg(kw['hearers'], t)}，他们彼此不晓得",
    lambda kw, D, t: f"{_ref(kw)}，这事{Lg(kw['hearers'], t)}是各自私下听{kw['speaker']}说的，彼此不晓得",
    lambda kw, D, t: f"{kw['speaker']}挨个私下说起{_ref(kw)}，听过的{Lg(kw['hearers'], t)}彼此不晓得",
    lambda kw, D, t: f"{Lg(kw['hearers'], t)}分头被{kw['speaker']}拉到一边，听到{_ref(kw)}，彼此不晓得旁人也听过",
]


def render(ctor, kw, D, t):
    """t 的最低位选句式，其余位选句内措辞。"""
    lst = T[ctor]
    return lst[t % len(lst)](kw, D, t // len(lst))


PREAMBLE = [
    "下面这个故事里，没提到的事，当事人以外的人一概不晓得。",
    "有人当面说起或写信说起某件事，听的人便信了，除非文中写明是假的。",
    "看见或打听到别人做了什么，只能由此推出那人心里的打算，听的人本人的打算不跟着变。",
    "每人的看法以最后一次得到的消息为准；暗中偷听、躲着看的人，当事人并不晓得他在。",
    "说某人是照某日某番话去安排的，就是说他的打算正是那番话说的；听的人本人的打算不跟着变。",
    "事后把某日那件事的底细摸清了，就如同当时亲眼看到了实情，连暗中在场的是谁也一并清楚。",
    "被识破的谎话，识破的人不当真；布置的假东西、迟到的信，看的人照它上面的样子推断。",
]


def template_texts():
    """selftest 用：把全部模板用占位名渲染一遍，返回文本（检查撞字）。"""
    out = []
    kw = dict(v="〔值〕", orig="〔值〕", fake="〔值〕", speaker="〔人〕", hearers=["〔人〕"], eaves="〔人〕",
              group=["〔人〕"], about=["〔人〕"], partners=["〔人〕"], tipsters=["〔人〕"], writer="〔人〕",
              reader="〔人〕", courier="〔人〕", accomplices=["〔人〕"], witnesses=["〔人〕"], p="〔人〕", q="〔人〕",
              intended="〔人〕", hearer="〔人〕", catcher="〔人〕", owner="〔人〕", named=["〔人〕"],
              learner="〔人〕", finders=["〔人〕"], watchers=["〔人〕"], planter="〔人〕", rd=9, x="〔人〕", y=["〔人〕"])
    for name, fs in T.items():
        for i in range(len(fs)):
            for D in DOMAINS.values():
                for t in range(16):
                    k2 = dict(kw)
                    if name == "intel":
                        k2["eaves"] = ["〔人〕"]
                    out.append(fs[i](k2, D, t))
                    k3 = dict(k2, tipsters=[], accomplices=[], witnesses=[], watchers=[], partners=[] if name == "lie9" else k2["partners"],
                              eaves=[] if name == "caught" else k2["eaves"])
                    out.append(fs[i](k3, D, t))
    out += PREAMBLE
    return out
