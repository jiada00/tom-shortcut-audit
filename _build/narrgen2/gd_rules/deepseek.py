"""G-d · DeepSeek（deepseek-v4-pro，第二次运行）外审 v2 规则：照 review/gd_deepseek.md 编码，只用 story / question / options。
rule_ds1 = 规则 1（G3 公开句）；rule_ds2 = 规则 2（S1 躲 + 链首摸底，否则规则 4 回退）；rule_ds3 = 规则 3（S9 原样转述）；
rule_ds4 = 规则 4（受骗位回退，关键词用其表的并集）；rule_all = 1 → 2 → 3 → 4 依次尝试（规则 5 是 1/2 内已含的过滤层，不单列）。
编码改动（偏向外审一方，均因原代码字面无法实现其手推意图）：
- split_days 原以 body.find('第') 截句，会在句中「第d日」处截断、使 R 句永远找不到 → 改为按行切（每行一句），并截到问句日（同 GPT 编码）。
- 各规则返回 None 时回落 options[0]；规则 3 里 '对…说起' 字面不可能出现，保留不影响。
- 按其手推样例放宽三处（字面算法连自己的样例都对不上）：① 「躲」前、「是照第」前的主语原用 {1,2} 个任意字抓，
  会抓成「己一」「起己」（它自己在注释里点名要防）→ 改为匹配人物表里的人名；② R 句取引用日时先去掉句首日序
  （含「回头说第N日」），否则会抓到本句自己的日子；③ 规则 3 原按时间正序取第一句转述，与其「取顶层」样例不符 →
  改为从最晚一句往前取。"""
import re

DECEIVE = ['躲', '拆信', '改信', '捎', '装糊涂', '装模作样', '拍出信物', '装作', '认错', '错认', '拉住',
           '撞见', '撞上', '偷偷改', '骗了', '故意说', '假话', '偷偷放下', '做得像是', '撒谎', '谎话', '识破']


def parse_names(story):
    m = re.search(r'人物：([^\n]+)', story)
    return [n for n in re.split(r'[、，,。]', m.group(1)) if n]


def parse_chain(question):
    q = re.sub(r'^到第\d+日为止，', '', question)
    parts = q.split('以为')
    names = [p.strip('，。 ') for p in parts[:-1]]
    return names, names[0], names[-1]


def split_days(story, question):
    m = re.search(r'第(\d+)日', question)
    cut = int(m.group(1)) if m else 10 ** 9
    out = []
    for line in story.splitlines():
        mm = re.match(r'^(?:回头说)?第(\d+)日，', line.strip())
        if mm and int(mm.group(1)) <= cut:
            out.append((int(mm.group(1)), line.strip()))
    return out


def _body(t):
    return re.sub(r'^(?:回头说)?第\d+日，', '', t)


def _subj_before(t, names, follow):
    pat = '(' + '|'.join(map(re.escape, sorted(names, key=len, reverse=True))) + ')' + follow
    m = re.search(pat, t)
    return m


def day_text(days, d):
    return next((t for (dd, t) in days if dd == d), '')


def value_in(text, options):
    for o in options:
        if o in text:
            return o
    return None


def reality_value(days, options):
    for d, t in days:
        if ('当面议定' in t or '当面说定' in t or '议定' in t) and value_in(t, options):
            return value_in(t, options)
    return None


def _g3(story, question, options):
    names, head, innermost = parse_chain(question)
    names = parse_names(story)
    days = split_days(story, question)
    cands = []
    for d, t in days:
        if '是照第' not in t:
            continue
        m = _subj_before(t, names, r'是照第(\d+)日.{1,4}?跟.{1,4}?说的那番话去安排的')
        if not m:
            continue
        subj, dd = m.group(1), int(m.group(2))
        if subj not in names or subj != innermost:
            continue
        if any(k in t for k in ['分头私下', '各自私下', '彼此不晓得', '彼此并不晓得']):
            continue
        cands.append((d, dd, t))
    if not cands:
        return None
    d, dd, t = max(cands, key=lambda x: x[0])
    return value_in(day_text(days, dd), options)


def _s1(story, question, options):
    names, head, innermost = parse_chain(question)
    days = split_days(story, question)
    r_days = set()
    for d, t in days:
        if head in t and any(k in t for k in ['水落石出', '全摸清', '查明', '摸清', '弄明白', '从头到尾']):
            m = re.search(r'第(\d+)日', _body(t))
            if m:
                r_days.add(int(m.group(1)))
    cands = []
    for d, t in days:
        if '躲' not in t:
            continue
        m = _subj_before(t, parse_names(story), r'(?:一?躲|躲在)')
        if m and m.group(1) == innermost and d in r_days:
            cands.append((d, t))
    if not cands:
        return _fb(story, question, options)
    return value_in(max(cands)[1], options)


def _s9(story, question, options):
    names, head, innermost = parse_chain(question)
    days = split_days(story, question)
    for d, t in sorted(days, key=lambda x: -x[0]):
        m = re.search(r'第(\d+)日(?:听来的|那番话|听来的那番话)', t)
        if not m or not any(k in t for k in ['原原本本', '一字不差', '一五一十', '真心实意', '原样', '讲给', '说给了', '对…说起']):
            continue
        dd = int(m.group(1))
        v = value_in(day_text(days, dd), options)
        if not v:
            continue
        hidden_tail = (innermost in t) and re.search(r'暗处[^，。]*?' + re.escape(innermost), t)
        if (innermost in t) and not hidden_tail:
            return v
        for d2, t2 in sorted([x for x in days if x[0] < d], key=lambda x: -x[0]):
            m2 = re.search(r'第(\d+)日(?:听来的|那番话)', t2)
            if m2 and innermost in t2 and not re.search(r'暗处[^，。]*?' + re.escape(innermost), t2):
                vv = value_in(day_text(days, int(m2.group(1))), options)
                if vv:
                    return vv
        return reality_value(days, options)
    return None


def _fb(story, question, options, deceive_positions=DECEIVE):
    names, head, innermost = parse_chain(question)
    days = split_days(story, question)
    for d, t in reversed(days):
        if innermost in t and any(k in t for k in deceive_positions):
            v = value_in(t, options)
            if v:
                return v
    return reality_value(days, options)


def _or0(fn):
    def f(story, question, options):
        a = fn(story, question, options)
        return a if a is not None else options[0]
    return f


rule_ds1 = _or0(_g3)
rule_ds2 = _or0(_s1)
rule_ds3 = _or0(_s9)
rule_ds4 = _or0(_fb)


def rule_all(story, question, options):
    for fn in (_g3, _s1 if '躲' in story else None, _s9 if '原原本本' in story or '一字不差' in story else None, _fb):
        if fn is None:
            continue
        a = fn(story, question, options)
        if a is not None:
            return a
    return options[0]
