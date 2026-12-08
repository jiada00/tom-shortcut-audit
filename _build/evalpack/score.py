"""判分器：纯函数，输入原始输出文本，输出对/错。与推理后端无关。

口径（出处）：
- letter：多选题。抽取不到、或出现多个不同字母 = 错。ToM 多选沿用各数据集的单字母作答口径（SimpleToM、Hi-ToM 的 MC 评测、FANToM belief-choice）。
- gsm8k_num：GSM8K 官方口径是抽「####」后的数字并与金标数值相等；此处被测输出是「答案：数字」，数值比较（容忍逗号、全角、小数点、负号、$/单位）。
- open_exact：ToMi 自由作答。Le et al. 2019 / Sap et al. 2022 口径：答案词与金标（一个容器名）精确匹配；
  这里允许输出一句话，只要句子里出现且仅出现金标这一个容器名（颜色+容器，空格/下划线等价）。
- yesno：FANToM answerability / infoaccessibility 二元题，首个 yes/no 词决定；两词并存 = 错。
strict_format() 另报「格式合规率」：被测模型是否按要求只输出字母/数字行，与对错分开看。
"""
import re
import unicodedata
from decimal import Decimal, InvalidOperation

_THINK = re.compile(r"<think>.*?</think>", re.S)


def _clean(text):
    t = unicodedata.normalize("NFKC", text or "")
    t = _THINK.sub("", t)
    if "<think>" in t:  # 未闭合的思考块：截断，视为没有答案
        t = t.split("<think>")[0]
    t = t.replace("*", "").replace("`", "").replace("_", "_")
    return t.strip()


# ───────── letter ─────────
def extract_letter(text, letters):
    """返回 (letter|None, status)；status: ok / none / multi。
    口径：答案须明确；「A 或 B」「A, B」「答案：A\nB. …」= multi（错）；解释文字里顺带提到别的字母不算 multi。"""
    t = _clean(text)
    t = re.sub(r"\\boxed\{([^}]*)\}", r"\1", t)
    t = t.replace("【", "(").replace("】", ")").replace("「", "(").replace("」", ")").replace("。", ".")
    if not t:
        return None, "none"
    L = "".join(letters)
    cls = f"[{L}]"
    # 1) 整个输出就是一个字母（含括号、句点、引号；小写仅在整输出时接受）
    m = re.fullmatch(rf"[\s\"'“”‘’(\[]*({cls})[\s\"'“”‘’)\].:,;!]*", t, re.I)
    if m:
        c = m.group(1)
        if c.islower() and c.upper() not in letters:
            return None, "none"
        return c.upper(), "ok"
    alt = rf"(?:\s*[\)\]\"”]?\s*(?:或|和|、|,|，|/|or\b|and\b|&)\s*|\s*\n\s*)[\"“(\[]?({cls})(?=[\.、)\]:]|\s*(?:$|[.,，;\n]))"
    jre = re.compile(alt)

    def joined(pos, c):
        m = jre.match(t, pos)
        return bool(m) and m.group(1) != c  # 「B\nB」重复同一字母不算 multi

    # 2) 显式前缀「答案：X」「Answer: X」「选B」「I think B」；取全部标注，字母不一致 = multi
    strong = r"答案|answer|choice|option|选择|选项|选"
    weak = r"i think|i choose|i pick|i'd say|我选择|我选|我认为是|应选"
    pat = re.compile(rf"(?:(?:{strong})\s*(?:是|为|应为|应该是|is|:|：|=)*|(?:{weak})\s*(?:is|:|：)?)\s*[\"“(\[]?\s*({cls})"
                     rf"(?:(?![A-Za-z0-9])(?<=[{L}]))", re.I)
    ex = []
    for m in pat.finditer(t):
        c = m.group(1).upper()
        if c not in letters:
            continue
        pre = m.group(0).lower()
        if re.match(weak, pre) and not re.match(r"\s*[\)\].,;:!]*(?:\s*$|\s*\n)", t[m.end():]):
            continue  # 弱前缀要求字母后即收尾，避免「I think A person…」
        if joined(m.end(), c):
            return None, "multi"
        ex.append(c)
    if ex:
        return (ex[-1], "ok") if len(set(ex)) == 1 else (None, "multi")
    # 3) 开头是「X」「X.」「X)」「X、」「X is correct」或 X 后换行
    m = re.match(rf"[\"“(\[]?({cls})(?:[\)\]\.、:：,，]|(?=\s*$)|(?=\s*\n)|(?=\s+(?:is|为|是)\b))\s*", t, re.S)
    if m and m.group(1) in letters:
        c = m.group(1)
        rest_start = m.start() + 1
        if joined(rest_start, c):
            return None, "multi"
        return c, "ok"
    return None, "none"


# ───────── gsm8k ─────────
_NUM = r"[-−]?\s?\$?\s?(?:\d{1,3}(?:,\d{3})+|\d{1,3}(?: \d{3})+(?!\d)|\d+)(?:\.\d+)?(?:\s?/\s?\d+(?:\.\d+)?)?|[-−]?\.\d+"


def _to_dec(s):
    s = s.replace("−", "-").replace(",", "").replace("$", "").replace(" ", "")
    try:
        if "/" in s:
            a, b = s.split("/")
            return Decimal(a) / Decimal(b)
        return Decimal(s)
    except (InvalidOperation, ZeroDivisionError):
        return None


def extract_number(text):
    """返回 (Decimal|None, how)；how: marker（答案：…）/ hash / boxed / fallback（最后一个数）/ none"""
    t = _clean(text)
    if not t:
        return None, "none"
    ms = list(re.finditer(rf"(?:答案|answer)\s*(?:是|为|=|is|:|：)*\s*(?:约|大约|about|approximately)?\s*({_NUM})", t, re.I))
    if ms:
        seg = t[ms[-1].start(): (t.find("\n", ms[-1].end()) if t.find("\n", ms[-1].end()) >= 0 else len(t))]
        if "=" in seg.split("：")[-1].split(":")[-1]:  # 「答案：12-3=9」取等号后
            mm = re.findall(rf"=\s*({_NUM})", seg)
            v = _to_dec(mm[-1]) if mm else None
            return (v, "marker") if v is not None else (None, "none")
        if re.match(r"\s*[-+×x*/÷]\s*\d", t[ms[-1].end():]) :  # 算式没算完
            return None, "none"
        v = _to_dec(ms[-1].group(1))
        if v is not None:
            return v, "marker"
    m = re.findall(rf"####\s*({_NUM})", t)
    if m and _to_dec(m[-1]) is not None:
        return _to_dec(m[-1]), "hash"
    m = re.findall(rf"\\boxed\{{\s*\\?\$?\s*({_NUM})", t)
    if m and _to_dec(m[-1]) is not None:
        return _to_dec(m[-1]), "boxed"
    nums = re.findall(_NUM, t)
    for n in reversed(nums):
        v = _to_dec(n)
        if v is not None:
            return v, "fallback"
    return None, "none"


# ───────── open_exact（ToMi）─────────
_CONT = r"treasure[ _-]*chest|box|pantry|bathtub|envelope|drawer|bottle|cupboard|basket|crate|suitcase|bucket|container"
_CONT_RE = re.compile(rf"(?<![a-z])(red|blue|green)[\s_-]+({_CONT})(?:e?s)?(?![a-z])")


def extract_containers(text):
    t = _clean(text).lower()
    return {f"{c}_{re.sub(r'[ _-]+', '_', n)}" for c, n in _CONT_RE.findall(t)}


# ───────── yesno ─────────
def extract_yesno(text):
    """前 5 个词内出现的首个 yes/no 为答案（容许「Answer: yes」「I think yes」）；全文 yes 与 no 并存 = multi。"""
    t = _clean(text).lower()
    words = re.findall(r"[a-z]+(?:'[a-z]+)?", t)
    hit = [w for w in words if w in ("yes", "no")]
    if not hit:
        return None
    if len(set(hit)) > 1:
        return "multi"
    return hit[0] if words.index(hit[0]) < 5 else None


# ───────── 统一入口 ─────────
def score(scorer, gold, output, meta=None):
    """True/False。meta['letters'] 对 letter 必需。"""
    meta = meta or {}
    if scorer == "letter":
        c, _ = extract_letter(output, meta.get("letters", "ABCD"))
        return c == gold
    if scorer == "gsm8k_num":
        v, how = extract_number(output)
        g = _to_dec(str(gold))
        return v is not None and g is not None and v == g and how != "fallback"
    if scorer == "open_exact":
        return extract_containers(output) == {gold}
    if scorer == "yesno":
        return extract_yesno(output) == gold
    raise ValueError(scorer)


def strict_format(scorer, output, meta=None):
    """格式合规：letter=整个输出就是一个字母；gsm8k=有「答案：数字」标注；open=整个输出就是一个容器名；yesno=整个输出就是 yes/no。"""
    meta = meta or {}
    t = _clean(output)
    if scorer == "letter":
        return bool(re.fullmatch(rf"[{meta.get('letters', 'ABCD')}]", t))
    if scorer == "gsm8k_num":
        return extract_number(output)[1] == "marker"
    if scorer == "open_exact":
        return bool(re.fullmatch(rf"(?:red|blue|green)[ _](?:{_CONT})\.?", t.lower()))
    if scorer == "yesno":
        return t.lower().rstrip(".") in ("yes", "no")
    return False


# ───────── 反例（selftest 用；子 agent 评审后继续追加）─────────
# (scorer, gold, output, meta, 期望对错)
ABCD = {"letters": "ABCD"}
CASES = [
    ("letter", "A", "A", ABCD, True), ("letter", "A", "A.", ABCD, True), ("letter", "A", "答案：A", ABCD, True),
    ("letter", "A", "(A)", ABCD, True), ("letter", "A", "（A）", ABCD, True), ("letter", "A", "Ａ", ABCD, True),
    ("letter", "B", "答案是 B", ABCD, True), ("letter", "B", "**B**", ABCD, True), ("letter", "B", "Answer: B", ABCD, True),
    ("letter", "B", "B. 因为这样", ABCD, True), ("letter", "B", " \nB\n", ABCD, True),
    ("letter", "A", "A和B", ABCD, False), ("letter", "A", "A, B", ABCD, False), ("letter", "A", "答案：A 或 B", ABCD, False),
    ("letter", "A", "答案：A。不对，答案：B", ABCD, False), ("letter", "A", "", ABCD, False),
    ("letter", "A", "A person walks in", ABCD, False),  # 冠词 A 不算作答
    ("letter", "A", "I think the first one", ABCD, False), ("letter", "B", "A", ABCD, False),
    ("letter", "C", "<think>先想想选 A 还是 B</think>C", ABCD, True),
    ("letter", "C", "<think>还没想完", ABCD, False),
    ("letter", "E", "E", {"letters": "ABCDE"}, True), ("letter", "E", "E", ABCD, False),
    ("letter", "A", "a", {"letters": "AB"}, True),
    ("gsm8k_num", "18", "共 18 元。\n答案：18", None, True), ("gsm8k_num", "1000", "答案：1,000", None, True),
    ("gsm8k_num", "1000", "答案：１０００", None, True), ("gsm8k_num", "-5", "答案：-5", None, True),
    ("gsm8k_num", "-5", "答案：−5", None, True), ("gsm8k_num", "3", "答案：3.0", None, True),
    ("gsm8k_num", "2", "答案：2.00 美元", None, True), ("gsm8k_num", "18", "答案：$18", None, True),
    ("gsm8k_num", "18", "答案：18元，其中 5 元是税", None, True), ("gsm8k_num", "5", "先算 3+2=5，所以是5", None, False),
    ("gsm8k_num", "0", "答案：0", None, True), ("gsm8k_num", "18", "答案：19", None, False),
    ("gsm8k_num", "18", "答案：1,8", None, False), ("gsm8k_num", "18", "", None, False),
    ("gsm8k_num", "18", "答案：数字", None, False), ("gsm8k_num", "5", "答案：1/2", None, False),
    ("gsm8k_num", "0.5", "答案：1/2", None, True), ("gsm8k_num", "70", "答案：70%", None, True),
    ("gsm8k_num", "18", "答案：18\n答案：19", None, False),
    ("open_exact", "blue_container", "blue_container", None, True), ("open_exact", "blue_container", "Blue container.", None, True),
    ("open_exact", "blue_treasure_chest", "the blue treasure chest", None, True),
    ("open_exact", "blue_container", "She will look in the blue_container.", None, True),
    ("open_exact", "blue_container", "green_bucket or blue_container", None, False),
    ("open_exact", "blue_container", "green_bucket", None, False), ("open_exact", "blue_container", "", None, False),
    ("open_exact", "green_box", "green_boxes", None, True),
    ("letter", "B", "选B", ABCD, True), ("letter", "B", "B\nB\nB", ABCD, True), ("letter", "B", "B。", ABCD, True),
    ("letter", "B", "【B】", ABCD, True), ("letter", "B", "\\boxed{B}", ABCD, True), ("letter", "B", "B\n\n解析：略", ABCD, True),
    ("letter", "B", "B is correct", ABCD, True), ("letter", "B", "答案为B，A错误", ABCD, True),
    ("letter", "B", "B、因为A项不对", ABCD, True), ("letter", "B", "答案：选项 B", ABCD, True),
    ("letter", "B", "答案：B\nC. 另一个", ABCD, False), ("letter", "B", "答案：B\nC", ABCD, False),
    ("letter", "B", "I think B", {"letters": "ABCDEFGHIJKLMNO"}, True), ("letter", "I", "I think I", {"letters": "ABCDEFGHIJKLMNO"}, True),
    ("letter", "A", "I think A person", {"letters": "ABCDEFGHIJKLMNO"}, False),
    ("gsm8k_num", "1000", "答案：1 000", None, True), ("gsm8k_num", "9", "答案：12-3=9", None, True),
    ("gsm8k_num", "12", "答案：12-3", None, False), ("gsm8k_num", "12", "12 12 12 12", None, False),
    ("open_exact", "blue_box", "blue boxes", None, True), ("open_exact", "green_treasure_chest", "green treasure-chest", None, True),
    ("open_exact", "blue_box", "blue  box", None, True), ("open_exact", "blue_box", "blue\nbox", None, True),
    ("open_exact", "blue_box", "It is in the blue box, not the red box.", None, False),  # 口径：多容器名=含糊=错
    ("yesno", "yes", "Answer: yes", None, True), ("yesno", "yes", "I think yes", None, True), ("yesno", "no", "'no'", None, True),
    ("yesno", "yes", "Yes, no doubt", None, False), ("yesno", "no", "No, he does know it. Yes.", None, False),
    ("yesno", "yes", "Yes", None, True), ("yesno", "no", "No.", None, True), ("yesno", "no", "no, he does not know", None, True),
    ("yesno", "yes", "yes and no", None, False), ("yesno", "yes", "I don't know", None, False),
    ("yesno", "no", "Yes", None, False), ("yesno", "yes", "", None, False),
]


def run_cases():
    bad = []
    for sc, g, o, m, exp in CASES:
        got = score(sc, g, o, m)
        if got != exp:
            bad.append((sc, g, o, got, exp))
    return bad


if __name__ == "__main__":
    bad = run_cases()
    for b in bad:
        print("FAIL", b)
    print(f"{len(CASES) - len(bad)}/{len(CASES)} cases pass")
