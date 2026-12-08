"""G-d · DeepSeek（deepseek-v4-pro，--pro）外审规则，照 review/gd_deepseek.md 编码。只用 story / question / options。
外审第 6 条（错认 / 诈知）只给了要点、没给算法，按提示词「含糊的规则无法编码，等于没交」不编码。
编码时的解释性选择（外审未写死的地方），均取最贴原文的读法：
- 「按日升序」：按 (日, 文本行号) 排序，取最后一个合格行；
- 取值：options 里第一个在句中以子串出现的值；
- 第 4 条「head+屏风后」、第 5 条「链尾紧跟禀报」字面上对不上外审自己的手推样例（原文是「甲、壬躲在屏风后」「己进来禀报」），
  按手推意图放宽为「head 在屏风后名单里」「链尾与禀报间隔 ≤3 字」——对外审有利，偏保守；
- rule_ds_combo：外审说「六条合起来覆盖全部 16 格」但没给合并次序 → 取 1–5 条所有合格行里最晚的一行。"""
import re

PRIV = ("悄悄", "私下", "分头私下", "挨个", "透了个底", "嚼舌头", "得了个信儿", "打探到", "拉到了一边")
PUB = ("当着", "都在场", "在场", "提了一句", "说起", "当众", "聚在一处", "当面说定")
PLANV = r"(已经|托人|吩咐|叫人|让人|派人|把信物|叫厨房|叫伙计|早吩咐|早让)"


def _setup(story, question):
    lines = [l.strip() for l in story.splitlines()]
    cast = next(l for l in lines if l.startswith("人物："))[3:].rstrip("。").split("、")
    P = "(?:" + "|".join(re.escape(c) for c in sorted(cast, key=len, reverse=True)) + ")"
    L = f"{P}(?:、{P})*"
    chain = re.findall(P + "(?=以为)", question)
    m = re.search(r"到第(\d+)日为止", question)
    cut = int(m.group(1)) if m else 10 ** 9
    rows = []
    for ln, l in enumerate(lines):
        mm = re.match(r"^(?:回头说)?第(\d+)日，(.*)$", l)
        if mm and int(mm.group(1)) <= cut:
            rows.append((int(mm.group(1)), ln, mm.group(2)))
    rows.sort()
    return dict(P=P, L=L, chain=chain, rows=rows)


def _v(s, options):
    return next((o for o in options if o in s), None)


def _list(E, s, pats):
    out = set()
    for p in pats:
        for m in re.finditer(p.replace("(L)", f"({E['L']})"), s):
            out |= set(re.findall(E["P"], m.group(1)))
    return out


def c1(E, options):
    ch, out = E["chain"], []
    if not ch:
        return out
    head, tail = ch[0], ch[-1]
    for d, ln, s in E["rows"]:
        if any(k in s for k in PRIV) or not any(k in s for k in PUB):
            continue
        if not re.search(re.escape(tail) + PLANV, s):
            continue
        aud = _list(E, s, [r"当着(L)的面", r"(L)都在场", r"(L)在场"])
        if head not in aud:
            continue
        v = _v(s, options)
        if v:
            out.append((d, ln, v))
    return out


def c2(E, options):
    ch, P, out = E["chain"], E["P"], []
    if not ch:
        return out
    tail = ch[-1]
    for d, ln, s in E["rows"]:
        if not ((("躲" in s and "偷听" in s) or "躲到窗下" in s or "躲在窗下" in s) and ("故意说" in s or "一唱一和" in s)):
            continue
        m = re.search(f"({P})(?:一?躲|偷听)", s) or re.search(f"躲着({P})偷听", s)
        if not m or m.group(1) != tail:
            continue
        v = _v(s, options)
        if v:
            out.append((d, ln, v))
    return out


def c3(E, options):
    ch, out = E["chain"], []
    if not ch:
        return out
    head, tail = ch[0], ch[-1]
    for d, ln, s in E["rows"]:
        if not ("信" in s and ("拆开改" in s or "半路拆" in s or "捎" in s)):
            continue
        if not re.search(re.escape(tail) + r"(收到|拿到)", s):
            continue
        alt = re.search(r"(?:拿到的信上写着|上面写着|写着)[^「]*「([^」]*)」", s)
        org = re.search(r"(?:其实原话是|原本写着)[^「]*「([^」]*)」", s)
        q = None
        if re.search(re.escape(head) + r"(帮着|搭了手|重新封好)", s):
            q = alt
        elif re.search(r"写信的" + re.escape(head), s) or re.search(re.escape(head) + r"那封托", s):
            q = org
        if q:
            v = _v(q.group(1), options)
            if v:
                out.append((d, ln, v))
    return out


def c4(E, options):
    ch, P, out = E["chain"], E["P"], []
    if len(ch) < 3:
        return out
    head, mid, tail = ch[0], ch[-2], ch[-1]
    for d, ln, s in E["rows"]:
        k = next((k for k in ("装模作样", "装起了糊涂", "装糊涂", "装得像真") if k in s), None)
        if not k:
            continue
        pos = s.index(k)
        # 装的人 = 关键词前最近的人名，跳过紧跟「跟前」的那个（「丁在庚跟前装…」里装的是丁）
        cands = [(m.start(), m.group(0)) for m in re.finditer(P, s[:pos]) if not s[m.end():].startswith("跟前")]
        if not cands or cands[-1][1] != tail:
            continue
        if re.search(re.escape(mid) + "跟前", s) and head in _list(E, s, [r"(L)(?:躲在)?屏风后", r"屏风后的(L)", r"屏风后头躲着(L)"]):
            v = _v(s, options)
            if v:
                out.append((d, ln, v))
    return out


def c5(E, options):
    ch, P, out = E["chain"], E["P"], []
    if not ch:
        return out
    head, tail = ch[0], ch[-1]
    t = re.escape(tail)
    dev = [
        (("禀报",), [t + ".{0,3}禀报", f"听{t}.{{0,3}}禀报"],
         [r"帘子后头藏着(L)", r"帘后藏着(L)", r"(L)藏在帘子?后", r"(L)在帘子后头", r"帘后的(L)"]),
        (("搬弄是非", "挑拨"), [f"等{t}", f"候着{t}", f"给{t}送行"],
         [r"门外的(L)", r"(L)在门外", r"(L)全程听见"]),
        (("撞见", "偷偷", "柴房"), [t + "偷偷", t + "把"],
         [r"(L)躲在柴房", r"柴房里躲着(L)", r"躲在柴房的(L)", r"(L)在院里", r"院里的(L)"]),
    ]
    for d, ln, s in E["rows"]:
        for kw, tp, op in dev:
            if not any(k in s for k in kw):
                continue
            if not any(re.search(p, s) for p in tp):
                continue
            if head not in _list(E, s, op):
                continue
            v = _v(s, options)
            if v:
                out.append((d, ln, v))
            break
    return out


def _mk(*fs):
    def r(story, question, options):
        E = _setup(story, question)
        rows = [x for f in fs for x in f(E, options)]
        return max(rows)[2] if rows else options[0]
    return r


rule_ds1, rule_ds2, rule_ds3, rule_ds4, rule_ds5 = (_mk(f) for f in (c1, c2, c3, c4, c5))
rule_ds_combo = _mk(c1, c2, c3, c4, c5)
