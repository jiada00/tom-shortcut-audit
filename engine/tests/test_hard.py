"""exp005 题生成器自检：成对翻转 · 题面硬规则 · 独立文本解题器（不读账本）· 旧规则句一致 · 确定性。"""
import re
from collections import Counter

from slab_engine import hard as H
from slab_engine import ladder as L

MOVE_RE = re.compile(r"(?:^|(?<=。))([^。]+?)把([^。]+?)从([^。]+?)里拿出来，放进了([^。]+?)里，挪的时候([^。]+)。")
MSG_RE = re.compile(r"(?:^|(?<=[。」]))([^。，]+?)(?:记错了位置，)?当着([^。，]+?)的面说：「([^。]+?)在([^。]+?)里。」")
CAUGHT_RE = re.compile(r"之前，([^。，]+?)亲眼抓到过([^。，]+?)撒谎")


def _events(s, chars):
    ev = []
    for m in MOVE_RE.finditer(s):
        mover, obj, src, dst, cl = m.groups()
        mover = mover.split("。")[-1]
        for c in chars:  # 去掉前面连着的铺垫句残留
            if mover.endswith(c):
                mover = c
        st = {}
        for part in cl.split("，"):
            for c in chars:
                if part.startswith(c) and c not in st:
                    st[c] = "watch" if part == c + "看着" else "no"
        ev.append((m.start(), "move", mover, obj, src, dst, st))
    for m in MSG_RE.finditer(s):
        ev.append((m.start(), "tell", m.group(1), m.group(2), m.group(4)))
    for m in CAUGHT_RE.finditer(s):
        ev.append((m.start(), "caught", m.group(1), m.group(2)))
    return sorted(ev)


def text_solve(it):
    s, chars, obj = it["story"], it["chars"], it["obj"]
    chain = it["chain"]
    belief = re.search(r"把" + re.escape(obj) + r"放进了(.+?)里", s).group(1)
    wlast, liars = None, set()
    for e in _events(s, chars):
        if e[1] == "move":
            _, _, mover, o, src, dst, st = e
            if o != obj:
                continue
            W = {mover} | {c for c, v in st.items() if v == "watch"}
            wlast = W
            if all(c in W for c in chain):
                belief = dst
        elif e[1] == "caught":
            liars.add((e[2], e[3]))
        else:
            _, _, T, Ls, claim = e
            if (wlast is not None and Ls in wlast) or (Ls, T) in liars:
                continue
            belief = claim
    return belief


def test_rule_base_identical_to_exp004():
    assert H.RULE_BASE == L.RULE_LINE


def test_ledger_by_hand():
    init = {"笔": "盒", "尺": "篮"}
    mv = [dict(obj="笔", mover="丁", src="盒", dst="袋", st={"甲": "watch", "乙": "watch", "丙": "out"}),
          dict(obj="尺", mover="丙", src="篮", dst="盒", st={"甲": "back", "乙": "watch", "丁": "watch"})]
    assert H.ledger_multi(init, mv, "笔", ("甲",)) == ("袋", "袋")
    assert H.ledger_multi(init, mv, "笔", ("甲", "乙", "丙")) == ("盒", "袋")  # 丙没看
    assert H.ledger_multi(init, mv, "尺", ("乙", "甲")) == ("篮", "盒")  # 甲背对着
    assert H.ledger_msg("盒", [("move", "乙", "盒", "篮", {"甲": "out", "丙": "watch"}), ("tell", "丙", "甲", "袋")], "甲", "笔") == ("袋", "篮")
    assert H.ledger_msg("盒", [("move", "乙", "盒", "篮", {"甲": "watch", "丙": "watch"}), ("tell", "丙", "甲", "袋")], "甲", "笔") == ("篮", "篮")
    assert H.ledger_msg("盒", [("caught", "甲", "丙"), ("move", "乙", "盒", "篮", {"甲": "out", "丙": "watch"}), ("tell", "丙", "甲", "袋")],
                        "甲", "笔") == ("盒", "篮")


def _items(n=8):
    return H.generate(n, n)


def test_pairs_flip_share_options_and_control():
    items = _items()
    by = {}
    for it in items:
        by.setdefault(it["pair_id"], []).append(it)
    for g in by.values():
        x = next(i for i in g if i["qkind"] == "belief" and i["version"] == "x")
        y = next(i for i in g if i["qkind"] == "belief" and i["version"] == "y")
        c = next(i for i in g if i["qkind"] == "ctrl_reality")
        assert x["answer"] != y["answer"] and x["options"] == y["options"] and x["question"] == y["question"]
        assert sorted(x["options"]) == sorted([x["answer"], y["answer"]]) and x["story"] != y["story"]
        assert c["answer"] == x["ledger_final_loc"] and c["answer"] in c["options"] and len(set(c["options"])) == 2


def test_text_solver_agrees_with_key():
    bad = [it["key"] for it in H.generate(30, 0) if it["qkind"] == "belief" and text_solve(it) != it["answer"]]
    assert not bad, (len(bad), bad[:5])


def test_hard_rule_every_move_states_everyone():
    for it in _items():
        if it["qkind"] != "belief":
            continue
        for m in MOVE_RE.finditer(it["story"]):
            mover = m.group(1)
            for c in it["chars"]:
                if mover.endswith(c):
                    mover = c
            for c in it["chars"]:
                if c != mover:
                    assert re.search(re.escape(c) + r"(看着|背对着没看|在门外)", m.group(5)), (it["pair_id"], m.group(0))


def test_cells_and_counts():
    items = H.generate(30, 12)
    c = Counter((i["type"], i["qkind"]) for i in items)
    assert len({t for t, _ in c}) == 12
    for t in {t for t, _ in c}:
        assert c[(t, "belief")] == 60 and c[(t, "ctrl_reality")] == 12
    assert len({i["key"] for i in items}) == len(items)
    assert Counter(i["story"] for i in items if i["qkind"] == "belief").most_common(1)[0][1] == 1


def test_deterministic():
    a = [(i["key"], i["story"], i["options"], i["answer"]) for i in H.generate(5, 3)]
    b = [(i["key"], i["story"], i["options"], i["answer"]) for i in H.generate(5, 3)]
    assert a == b
