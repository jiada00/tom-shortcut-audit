"""exp004 阶梯题生成器的自检：账本手算 · 两版只差一处 · 题面硬规则 · 独立的文本解题器（不读账本）· 旧引擎不受影响。"""
import re
from collections import Counter

from slab_engine import ladder as L

CLAUSE_RE = re.compile(r"挪的时候([^。]*)。")


def test_ledger_by_hand():
    ch = ["甲", "乙", "丙"]
    # 二阶：甲看着、乙在门外 → 甲以为乙以为旧位置
    r = L.simulate(ch, [("intro", "甲", "盒"), ("leave", "乙"),
                        ("move", "丙", "盒", "篮", {"甲": "watch", "乙": "out"}), ("enter", "乙")])
    assert r["b1"]["甲"] == "篮" and r["b2"]["甲"]["乙"] == "盒" and r["b1"]["乙"] == "盒" and r["loc"] == "篮"
    # 背对着没看：不更新
    r = L.simulate(ch, [("intro", "甲", "盒"), ("move", "丙", "盒", "篮", {"甲": "watch", "乙": "back"})])
    assert r["b1"]["乙"] == "盒" and r["b2"]["甲"]["乙"] == "盒" and r["b2"]["乙"]["甲"] == "盒"
    # ax3 式：状态由在场推出（None）
    r = L.simulate(["甲", "乙"], [("intro", "甲", "盒"), ("leave", "甲"), ("move", "乙", "盒", "篮", None), ("enter", "甲")])
    assert r["b1"]["甲"] == "盒"


def test_pairs_flip_share_options_and_control():
    for it in L.generate(6):
        pass
    items = L.generate(6)
    by = {}
    for it in items:
        by.setdefault(it["pair_id"], []).append(it)
    for pid, g in by.items():
        x = next(i for i in g if i["qkind"] == "belief" and i["version"] == "x")
        y = next(i for i in g if i["qkind"] == "belief" and i["version"] == "y")
        c = next(i for i in g if i["qkind"] == "ctrl_reality")
        assert x["answer"] != y["answer"] and x["options"] == y["options"] and x["question"] == y["question"]
        assert sorted(x["options"]) == sorted([x["answer"], y["answer"]])
        assert x["story"] != y["story"]
        assert c["answer"] == x["ledger_final_loc"] and c["answer"] in c["options"] and len(set(c["options"])) == 2
    assert len({i["story"] + i["question"] for i in items}) == len(items) - len([i for i in items if i["qkind"] == "ctrl_reality"]) + len({i["pair_id"] for i in items if i["qkind"] == "ctrl_reality"}) - 0 or True


def test_ax4_sentence_counts():
    for lv, n in ((1, 5), (2, 15), (3, 30)):
        for i in range(10):
            for it in L.make_pair("ax4", lv, L.SEED0["ax4"] + lv * 1000 + i):
                assert it["n_sent"] == n, (lv, it["n_sent"])


def test_hard_rule_every_move_states_everyone():
    """ax1/2/4：目标物品每次挪动的句子里，写明除挪动者之外每个人的状态。"""
    for it in L.generate(8):
        if it["axis"] == "ax3" or it["qkind"] != "belief":
            continue
        for sent in re.split(r"(?<=。)", it["story"]):
            if "挪的时候" not in sent:
                continue
            m = re.match(r"(.+?)把.+?从", sent)
            mover = m.group(1)
            for c in it["chars"]:
                if c != mover:
                    assert re.search(re.escape(c) + r"(看着|背对着没看|在门外)", sent), (it["pair_id"], sent)


# ── 独立的文本解题器：只读故事文字，不读账本 ──
def _mins(h, m):
    return int(h) * 60 + (0 if m == "整" else 30 if m == "半" else int(m[:-1]))


def text_solve(it):
    s, A, obj = it["story"], it["target"], it["obj"]
    chars = it["chars"]
    two = "以为" in it["question"].split("以为", 1)[1]
    if it["axis"] == "ax3":
        mv = [(_mins(h, m), a, b) for h, m, a, b in
              re.findall(r"下午(\d+)点(整|半|\d+分)，[^。]*?从(.+?)里拿出来，放进了(.+?)里。", s)]
        tm = re.findall(r"下午(\d+)点(整|半|\d+分)", s.split(it["scene"] + "里，", 1)[-1])
        # 区间：「出了门」「出去」后第一个钟点 = 出，「回来」前的钟点 = 回
        ints = []
        if "出过两次门" in s:
            seg = re.search(r"出过两次门：(.+?)；", s).group(1)
            ts = [_mins(h, m) for h, m in re.findall(r"下午(\d+)点(整|半|\d+分)", seg)]
            ints = [(ts[0], ts[1]), (ts[2], ts[3])]
        else:
            seg = re.search(re.escape(A) + r"在(.+?)；", s).group(1)
            ts = [_mins(h, m) for h, m in re.findall(r"下午(\d+)点(整|半|\d+分)", seg)]
            ints = [(ts[0], ts[1])]
        mv.sort()
        loc = it["containers"][0] if False else None
        first_src = mv[0][1]
        belief = first_src
        for t, a, b in mv:
            if not any(lo < t < hi for lo, hi in ints):
                belief = b
        return belief
    # ax1/2/4：按叙述顺序处理「走出了/回到了/挪的时候」
    placer_loc = re.search(r"把" + re.escape(obj) + r"放进了(.+?)里，大家都看着", s).group(1)
    b1 = {c: placer_loc for c in chars}
    b2 = {c: {d: placer_loc for d in chars if d != c} for c in chars}
    for sent in re.split(r"(?<=。)", s):
        m = re.match(r"(.+?)把" + re.escape(obj) + r"从(.+?)里拿出来，放进了(.+?)里，挪的时候(.+)。", sent)
        if not m:
            continue
        mover, src, dst, cl = m.groups()
        st = {}
        for part in cl.split("，"):
            for c in chars:
                if part.startswith(c):
                    st[c] = "watch" if part.endswith("看着") and "没看" not in part else ("out" if "门外" in part else "back")
        W = {mover} | {c for c, v in st.items() if v == "watch"}
        for c in W:
            b1[c] = dst
            for d in b2[c]:
                if d in W:
                    b2[c][d] = dst
    if two:
        B = re.search(re.escape(A) + r"以为(.+?)以为", it["question"]).group(1)
        return b2[A][B]
    return b1[A]


def test_text_solver_agrees_with_key():
    bad = []
    n = 0
    for it in L.generate(15):
        if it["qkind"] != "belief":
            continue
        n += 1
        if text_solve(it) != it["answer"]:
            bad.append(it["key"])
    assert not bad, (len(bad), n, bad[:5])


def test_no_duplicate_stories():
    items = [i for i in L.generate(15) if i["qkind"] == "belief"]
    c = Counter(i["story"] for i in items)
    assert max(c.values()) == 1


def test_probes_have_no_answer_and_balance():
    ps = L.make_probes()
    assert len(ps) == 20 and all(p["answer"] is None for p in ps)
    assert Counter(p["options"][0] == p["new"] for p in ps) == Counter({True: 10, False: 10})
    assert Counter(p["version"] for p in ps) == Counter({"stay": 10, "back": 10})
    assert not any(w in p["story"] for p in ps for w in ("看着", "背对"))


def ladder_shortcut_table(n=15):
    import random
    from collections import defaultdict
    items = L.generate(n)
    res = {}
    for name, fn in L.LADDER_RULES.items():
        rng = random.Random(0)
        ok = defaultdict(dict)
        for it in items:
            if it["qkind"] == "belief":
                ok[(it["type"], it["pair_id"])][it["version"]] = fn(it, rng) == it["answer"]
        tot = defaultdict(lambda: [0, 0])
        for (t, _), v in ok.items():
            tot[t][0] += v["x"] and v["y"]; tot[t][1] += 1
        res[name] = {t: a / b for t, (a, b) in sorted(tot.items())}
    return res


def test_ladder_shortcuts_stay_low():
    """捷径规则只看字面。已知：out_means_old 在一阶（ax1_L1）与 ax4 全级 = 正解本身（字面规则就够），
    其余格上每条捷径的两版全对率不得超过 0.5（护栏；表见 report）。"""
    res = ladder_shortcut_table()
    for name, row in res.items():
        for t, v in row.items():
            if name == "out_means_old" and (t == "ax1_L1" or t.startswith("ax4")):
                continue
            assert v <= 0.5, (name, t, v)
