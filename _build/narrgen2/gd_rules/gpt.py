"""G-d · GPT（codex，--pro）外审 v2 规则：照 review/gd_gpt.md 的代码逐条编码，只用 story / question / options。
rule_1…rule_6 = 外审六条（各自经 make() 包装：多条合格取引用日最晚）；rule_all = 六条的 test 一起参与、同一取法（主代理加，偏向外审）。
编码改动（偏向外审一方）：人名编码字母类由 [A-J] 放宽为 [A-Z]，防人物多于 10 人时漏配；make() 在单个 test 抛异常时跳过该候选。"""
import re

AZ = "[A-Z]"


def people(s):
    return set(re.findall(AZ, s))


def rx(p):
    return p.replace("%", "@(?:、@)*").replace("@", AZ)


def grab(s, *patterns):
    for p in patterns:
        m = re.search(rx(p), s)
        if m:
            return m[1]
    return ""


def survey(r):
    return re.search("底细|事后|后来|水落石出|查明", r)


def rising(seq, hidden, public):
    ranks = [0 if x in hidden else 1 if x in public else -1 for x in seq]
    return -1 not in ranks and ranks == sorted(ranks)


def make(*tests):
    def solve(story, question, options):
        lines = [line.strip() for line in story.splitlines()]
        i = next(i for i, line in enumerate(lines) if line.startswith("人物："))
        names = lines[i][3:].rstrip("。").split("、")
        table = {name: chr(65 + j) for j, name in enumerate(names)}
        pat = "|".join(map(re.escape, sorted(names, key=len, reverse=True)))

        def encode(s):
            return re.sub(pat, lambda m: table[m[0]], s)

        c = "".join(re.findall(r"([A-Z])以为", encode(question)))
        end = int(re.search(r"第(\d+)日", question)[1])
        events = {}
        for j, line in enumerate(lines[i + 1:]):
            m = re.fullmatch(r"(?:回头说)?第(\d+)日，(.*)", line)
            if m and int(m[1]) <= end:
                events[int(m[1])] = (j, m[2])
        hits = []
        for day, (j, raw) in events.items():
            m = re.search(r"第(\d+)日", raw)
            if not m:
                continue
            ref = int(m[1])
            if ref not in events or ref >= day:
                continue
            src = events[ref][1]
            v = sorted((o for o in options if o in src), key=lambda o: (src.index(o), options.index(o)))
            if not v:
                continue
            for test in tests:
                try:
                    ans = test(c, encode(src), encode(raw), v)
                except Exception:  # noqa: BLE001
                    ans = None
                if ans is not None:
                    hits.append((day, j, -options.index(ans), ans))
                    break
        return max(hits)[-1] if hits else options[0]
    return solve


def speech(c, s, r, v):
    if (c[-1] + "是照第" in r
            and not re.search("分头|私下|彼此", r)
            and any(set(c[:-1]) <= people(x) for x in re.findall(rx("%"), r))):
        return v[0]


def stage(c, s, r, v):
    if (survey(r) and grab(r, "(@)") == c[0]
            and re.search("装糊涂|装起了糊涂|装模作样|装得像真的一样|一件信物|亮出信物", s)):
        t, h, p = s, people(r) - {c[0]}, c[1:-1]
    elif re.search("装作|装得", r) and re.search("识破|没上|没说破|心里有数", s):
        t, p = r, c[:-1]
        h = people(grab(t, "(?:屏风后的|屏风后头躲着)(@)", "(@)躲在屏风后"))
    else:
        return
    actor = grab(t, "(@)(?=当着|装起了|装模作样|装得像|拍出|亮出|把一件信物|在%跟前|照第|故意照第|将计就计|装作)")
    audience = people(grab(t, "当着(%)", "(?:在|演给)(%)(?:跟前|看的)",
                           "(%)(?:在堂上|都在场|眼看着|都瞧在眼里)"))
    if actor == c[-1] and p[-1] in audience and set(p[:-1]) <= audience | h:
        return v[0]


def concealed(c, s, r, v):
    if (survey(r) and grab(r, "(@)") == c[0]
            and re.search("柴房|撞见|撞上|对上了眼|禀", s)):
        h = people(grab(s, "(%)(?:躲在柴房|藏在帘子|在帘子后)",
                        "(?:柴房里躲着|躲在柴房的|帘后的|帘后藏着|帘子后头藏着)(%)"))
        if rising(c[1:], h | (people(r) - {c[0]}), people(s) - h):
            return v[0]
    if (re.search("听来的|一字不差|真心实意地转给", r)
            and re.search("假话|骗了|上当", s)):
        h = people(grab(r, "(?:暗处藏着|暗处的)(%)", "(%)躲在暗处"))
        if rising(c, h, people(r) - h):
            return v[0]


def heard(c, s, r, v):
    if not survey(r) or grab(r, "(@)") != c[0] or not set(c) <= people(s + r):
        return
    if "窗下" in s:
        a = grab(s, "(@)(?=一躲到窗下|躲在窗下|躲到了窗下)")
        k = c[-1]
        if a == k or (a == c[-2] and re.search(rx(f"(?:@和{k}|{k}和@)(?:早瞧|瞧)"), s)):
            return v[0]
    if "低声" in s and re.search("错认|认错|拉住", s):
        actual = grab(s, "(?:拉住了|落进了|把)(@)(?=，|耳朵|错认作)", "(@)被")
        speaker = grab(s, "(@)(?=认错了人|要找|把@错认作)", "被(@)(?:拉住|错认作)")
        intended = grab(s, "(?:错认作|要找|本该交代给)(@)", "(@)压根不晓得")
        if c[-1] in (actual, speaker) and (not intended or intended not in c[1:-1]):
            return v[0]


def action(c, s, r, v):
    a = grab(s, "(@)(?:已经|早让|早吩咐|派人去|让人在|叫人|派去的人)")
    if not a:
        return
    t = grab(s, "(?:专等|去给|等|给)(@)(?:送行|[」，。])", "(@)(?:一到|要去的|要对的)")
    if (survey(r) and grab(r, "(@)") == c[0]
            and re.search("挑拨|搬弄是非|凭空编|把编好的话说了出来", s)):
        listener = grab(s, "(@)(?=耳边|听@挑拨|是听@说的)", "对(@)搬弄")
        speaker = grab(s, "(@)(?=凑到|正拿|挑拨说|编了这套话|说的，是说的人)")
        if list(c[1:]) in ([listener, a], [listener, speaker, a], [listener, a, t]):
            return v[0]
    if "放下" in r and "东西" in s:
        h = people(grab(r, "(?:暗处躲着|暗处的)(%)", "(%)(?:躲在暗处|在暗处)"))
        u = people(r) - h
        for tail in ([a], [a, t]):
            k = len(tail)
            if list(c[-k:]) == tail and c[-k - 1] in u and rising(c[:-k], h, u):
                return v[0]


def letter(c, s, r, v):
    if (len(v) != 2 or not survey(r) or grab(r, "(@)") != c[0]
            or not set(c) <= people(s + r)):
        return
    for pat, order, reverse in [
        ("(@)收到(@)托(@)捎", "rwm", 1),
        ("(@)那封托(@)捎给(@)", "wmr", 0),
        ("(@)替(@)给(@)捎信", "mwr", 0),
        ("(@)写信给(@).*?托(@)捎", "wrm", 0),
        ("(@)拿到的信.*?是(@)半路拆.*?写信的(@)", "rmw", 1),
        ("(@)半路拆了(@)写给(@)", "mwr", 0),
    ]:
        m = re.search(rx(pat), s)
        if m:
            z = dict(zip(order, m.groups()))
            old, new = v[::-1] if reverse else v
            if c[-1] == z["w"]:
                return new if c[-2] == z["r"] else old
            if c[-1] == z["r"]:
                return old if c[-2] == z["w"] else new
            return


rule_1 = make(speech)
rule_2 = make(stage)
rule_3 = make(concealed)
rule_4 = make(heard)
rule_5 = make(action)
rule_6 = make(letter)
rule_all = make(speech, stage, concealed, heard, action, letter)
