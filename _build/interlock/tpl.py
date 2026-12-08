"""exp017 · 句子模板、别称、读时取值短语、前言（全部原创中文）。

约定：模板正文与别称不含人名池里的任何字；渲染只做名字 / 值的替换，所以「两人名对调」= 该句里两名字互换。
"""
from __future__ import annotations

NAMES = ["阿福", "小翠", "秋菱", "大牛", "柳二", "杜三", "春桃", "石头", "阿九", "小满",
         "冬生", "喜鹊", "莲生", "阿蛮", "青禾", "宝珠"]

# 地名 → 别称（等价表述；读者应能一一对上）
ALIAS = {
    "茶楼": "喝茶的那座楼", "柳林": "那片柳树林子", "码头": "卸货的埠头", "药铺": "抓药的铺子",
    "渡口": "摆渡的河口", "桥头": "石桥那一头", "竹林": "那片竹子林", "祠堂": "供祖宗的堂屋",
    "磨坊": "推磨的坊子", "当铺": "押东西的铺面", "酒肆": "卖酒的小馆", "古井": "那口老井边",
    "染坊": "染布的作坊", "米行": "卖米的行栈",
}
VALUES = list(ALIAS)

# 读时取值短语：nested = [a, b]（a 那一刻以为 b 打算碰头的地方）；single = [a]
SIGMA_PH = {
    "nested": ["{a}所知{b}要去的那处", "{a}打听来的{b}的去处", "{a}眼里{b}定下的地方"],
    "single": ["{a}自己认定的那处", "{a}心里的碰头处", "{a}所知的碰头地方"],
}

PREAMBLE = (
    "下面这个故事里，没提到的事，当事人以外的人一概不晓得。有人当面说起或写信说起碰头的地方，"
    "听的人便信了，除非文中写明是做戏、装样子或认错了人。看见或打听到别人做了什么，只能由此推出那人心里的打算，"
    "听的人本人的打算不跟着变。暗中偷听、躲着看的人，当事人并不晓得他在；事先知道是做戏、看穿是装样子的人，"
    "自己不当真。每人的看法以最后一次得到的消息为准。\n"
    "文中「某甲所知某乙要去的那处」「某甲打听来的某乙的去处」「某甲眼里某乙定下的地方」，都指那一刻某甲心里以为"
    "某乙打算碰头的地方；「某甲自己认定的那处」「某甲心里的碰头处」「某甲所知的碰头地方」，指那一刻某甲自己以为的"
    "碰头地方。地名有时用别称，如「抓药的铺子」就是药铺。"
)

# 每种句式：主句若干变体（人名次序不同）+ 可选角色的附加小句
TPL = {
    "staged": dict(main=[
        "{sp}知道{ea}躲在窗下，故意对{pa}说要到{V}碰头；{pa}心里有数，窗下的{ea}没看出是做戏",
        "{pa}陪着{sp}演了一出：两人明知{ea}藏在屏风后头，{sp}故意说碰头改在{V}，屏风后的{ea}信以为真",
    ], extra=dict(tp="——是{tp}事先通的风")),
    "letter": dict(main=[
        "{w}写信叫{r}到{O}碰头，托{c}捎去；{c}半路拆开，把地方改成了{V}，{w}和{r}都蒙在鼓里",
        "{c}替{w}给{r}送信，路上偷偷拆了，原信写的是{O}，他改成{V}再封好；{r}拿到信并不起疑",
    ], extra=dict(acc="，{acc}在旁看着他拆信、改信")),
    "pretend": dict(main=[
        "{sp}当着{h}的面，装作要照{V}去碰头的样子，心里其实另有打算",
        "{h}看见{sp}收拾行装，像是要去{V}碰头——{sp}这是装给人看的",
    ], extra=dict(wt="；{wt}躲在一旁，看穿了他是装的")),
    "intel": dict(main=[
        "{sp}把{V}当作要紧消息报给了{h}，门外的{ea}听了个一清二楚，屋里两人全不知情",
        "{ea}躲在帐后，听见{sp}向{h}禀报：碰头在{V}，屋里两人没察觉帐后有人",
    ], extra={}),
    "misaddr": dict(main=[
        "{sp}在暗处把{V}低声说给了{it}——其实黑地里站着的是{hr}，{hr}心知他认错了人",
        "{sp}隔着门帘告诉{it}碰头在{V}，答话的却是{hr}；{hr}知道他把自己当成了{it}，{it}本人什么也不知道",
    ], extra=dict(wt="；{wt}在近旁听见了，两人都没察觉")),
    "caught": dict(main=[
        "{ow}背着众人把碰头挪到了{V}，正被{ca}撞见，两人心照不宣",
        "{ca}撞见{ow}偷偷把碰头改到{V}，{ow}也知道被他看见了",
    ], extra=dict(ea="；暗处的{ea}也看在眼里，那两人都没察觉")),
    "relay": dict(main=["{sp}悄悄告诉{h}：到{V}碰头", "{h}从{sp}嘴里打探到：碰头在{V}"], extra={}),
    "ont": dict(main=["{g}私下商量，把碰头改到了{V}，没让旁人知道"], extra={}),
    "ont1": dict(main=["{g}独自拿定主意，把碰头改到了{V}，谁也没告诉"], extra={}),
    "report": dict(main=["{sp}私下对{h}透了底：{a}早叫伙计去{V}占了座",
                         "{h}从{sp}那里得了个信儿：{a}已经让人往{V}送茶点"], extra={}),
    "report2": dict(main=["{sp}私下对{h}透了底：{a}是照着{b}的吩咐，叫伙计去{V}占了座"], extra={}),
}
ROLE_ORDER = {"staged": ["sp", "pa", "ea", "tp"], "letter": ["w", "r", "c", "acc"], "pretend": ["sp", "h", "wt"],
              "intel": ["sp", "h", "ea"], "misaddr": ["sp", "it", "hr", "wt"], "caught": ["ow", "ca", "ea"],
              "relay": ["sp", "h"], "ont": ["g"], "report": ["sp", "h"]}


def join(x):
    return "、".join([x] if isinstance(x, str) else list(x))


def val_phrase(v, literal):
    return v if literal else ALIAS[v]


def sigma_phrase(sigma, k):
    shape = "nested" if len(sigma) == 2 else "single"
    ph = SIGMA_PH[shape][k % len(SIGMA_PH[shape])]
    return ph.format(a=sigma[0], b=sigma[1] if len(sigma) == 2 else "")


def render(spec, var, lit_v, lit_o, sig_k):
    """var = 主句变体号；lit_v / lit_o = 值 / 原信值用字面还是别称；sig_k = 读时取值短语变体号。"""
    k = spec["kind"]
    key = "report2" if k == "report" and len(spec["about"]) == 2 else k
    if k == "ont" and len(spec["roles"]["g"]) == 1:
        key = "ont1"
    T = TPL[key]
    r = spec["roles"]
    if spec.get("v") is None:
        V = sigma_phrase(spec["sigma"], sig_k)
    else:
        V = val_phrase(spec["v"], lit_v)
    kw = {x: join(y) for x, y in r.items() if y}
    kw["V"] = V
    if k == "letter":
        kw["O"] = val_phrase(spec["orig"], lit_o)
    if k == "report":
        kw["a"] = spec["about"][0]
        if len(spec["about"]) == 2:
            kw["b"] = spec["about"][1]
    s = T["main"][var % len(T["main"])].format(**kw)
    for role, suf in T["extra"].items():
        if r.get(role):
            s += suf.format(**kw)
    return s
