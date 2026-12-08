import json
import pytest

from slab_engine import know_gen as G
from slab_engine.know_ctrl import check_controls, generate_controls
from slab_engine.know_eval import (impossible_verdict, parse_answer, select_smoke, summarize, user_msg)

OPTS = ["红色", "蓝色", "绿色", "黄色"]


@pytest.mark.parametrize("raw,idx", [
    ("A", 0), ("b", 1), ("C.", 2), ("（D）", 3), ("**B**", 1), ("  c \n", 2), ("Ｂ", 1),
    ("1", 0), ("4。", 3),
    ("答案：C", 2), ("答案: b", 1), ("最终答案是 D", 3), ("Answer: A", 0),
    ("先想一想……\n所以\n答案：B", 1), ("答案：B\n因为蓝色", 1),
    ("B. 蓝色", 1), ("B、蓝色。", 1), ("答案：B. 蓝色", 1),
    ("蓝色", 1), ("绿色。", 2),
    ("<think>A 或 B？</think>C", 2), ("<thinking>x</thinking>\nB", 1), ("分析了半天。\n\nA", 0), ("先看 B 的情况……\n所以\nC.", 2), ("<think>x</think>\n答案：D", 3),
])
def test_parse_valid(raw, idx):
    assert parse_answer(raw, OPTS)["idx"] == idx


@pytest.mark.parametrize("raw", [
    "", "   ", "A 或 B", "A和B", "AB", "E", "5", "0", "9", "答案：E",
    "答案：A\n……\n答案：B",  # 首末行冲突
    "答案：A 蓝色",  # 字母与原文矛盾
    "A. 蓝色",  # 字母与选项原文不符
    "<think>还没想完", "<thinking>还没想完", "推理过程……\n所以选 a", "推理过程……\nE", "我认为应该是红色或者蓝色，因为……",
    "这道题需要仔细分析。首先，小明离开了房间，然后小红进来……所以我觉得是蓝色吧",
    "好的", "红色蓝色", "不知道", "无法判断", "我不知道。", "信息不足，无法确定",
])
def test_parse_invalid(raw):
    r = parse_answer(raw, OPTS)
    assert r["idx"] is None and r["rule"].startswith("invalid:")


def test_parse_duplicate_option_text():
    assert parse_answer("红色", ["红色", "红色", "绿色", "黄色"])["rule"] == "invalid:duplicate_option_text"


def test_parse_option_count_lt4():
    assert parse_answer("D", ["a", "b", "c"])["idx"] is None


def _items(golds, ctl=False):
    out = []
    for p, (g0, g1) in enumerate(golds):
        for v, g in ((0, g0), (1, g1)):
            d = dict(id=f"A0-{p}-{v}", type="A", tier=0, pair=p, ver=v, gold=g)
            out.append(d)
    return out


def test_summarize_pairwise_and_invalid():
    its = _items([(0, 1), (2, 3), (1, 1), (0, 0)])
    preds = {"A0-0-0": 0, "A0-0-1": 1,      # 对
             "A0-1-0": 2, "A0-1-1": 0,      # 半对
             "A0-2-0": None, "A0-2-1": 1,   # 无效 → 计错
             # pair 3 缺失 → 计错
             }
    s = summarize(its, preds)
    c = s["cells"]["A0"]
    assert c["n_pairs"] == 4 and c["P"] == .25
    assert c["single"] == 4 / 8
    assert c["valid_rate"] == 5 / 8
    # 只算两版都有效的对：pair0 对、pair1 半对 → 1/2
    assert c["P_valid_only"] == .5 and c["n_pairs_both_valid"] == 2
    assert s["types"]["A"]["P"] == .25 and s["overall"]["P_type_equal"] == .25


def test_summarize_position_and_consistency():
    its = _items([(0, 0), (1, 1)])
    p1 = {i["id"]: 0 for i in its}
    p2 = {i["id"]: (0 if i["pair"] == 0 else None) for i in its}
    s = summarize(its, p1, p2)
    assert s["position"]["A"] == 1.0 and s["max_position"] == 1.0
    assert s["consistency"]["agree_all"] == .5 and s["consistency"]["agree_both_valid"] == 1.0
    assert impossible_verdict(s, flagship=False)  # 位置 > .5


def test_summarize_empty_preds_no_crash():
    s = summarize(_items([(0, 1)]), {})
    assert s["cells"]["A0"]["P"] == 0 and s["position"]["A"] is None and s["overall"]["valid_rate"] == 0


def test_controls_summary_and_gate():
    its = [dict(id=f"c{i}", type="A", tier=0, pair=i, ver=0, gold=0, ctl=k) for i, k in enumerate(["real"] * 4 + ["pres"] * 4 + ["full"] * 4)]
    preds = {i["id"]: 0 for i in its}
    preds["c0"] = 1
    s = summarize(its, preds)
    assert s["control_gate"]["real"]["acc"] == .75 and not s["control_gate"]["real"]["passed"]
    assert s["control_gate"]["pres"]["passed"] and s["control_gate"]["full"]["passed"]
    assert "cells" in s and s["cells"] == {}  # 控制题不进主格
    assert impossible_verdict(summarize(its, {i["id"]: 1 for i in its}), True)


def test_select_smoke():
    its = _items([(0, 0)] * 6)
    assert len(select_smoke(its, 4)) == 8


def test_use_split_restores():
    assert G._SPLIT == "dev"
    with G.use_split("val"):
        assert G._SPLIT == "val"
    assert G._SPLIT == "dev"
    with pytest.raises(ValueError):
        with G.use_split("nope"):
            pass
    assert G._SPLIT == "dev"


def test_controls_gen_and_checks():
    items = generate_controls("dev", 4, 12900000)
    assert len(items) == len(G.TYPES) * 3 * 4
    bad = [c["name"] for c in check_controls(items) if not c["ok"] and not c["name"].startswith("K6")]  # K6 线按 n=24 判，见 _ctl_items_big
    assert not bad, bad
    assert all(it["options"][it["gold"]] == it["gold_label"] for it in items)
    assert generate_controls("dev", 4, 12900000) == items  # 确定性
    assert "A." in user_msg(items[0]) and items[0]["question"] in user_msg(items[0])


def test_check_items_and_wilson():
    from slab_engine.know_eval import check_items, wilson
    ok = dict(id="x", options=list("abcd"), gold=1, gold_label="b")
    assert check_items([ok]) == 1
    for bad in (dict(ok, gold_label="c"), dict(ok, gold=4), dict(ok, options=list("abca"))):
        with pytest.raises(AssertionError):
            check_items([bad])
    with pytest.raises(AssertionError):
        check_items([ok, ok])
    lo, hi = wilson(3, 60)
    assert lo < 1 / 16 < hi


# ───────── ctl2：控制题重做 ─────────

def test_parse_answer_tag_R7():
    assert parse_answer("<answer>D</answer>", OPTS) == dict(idx=3, rule="R7")
    assert parse_answer("<answer>E</answer>", OPTS)["idx"] is None


def test_unalias_roundtrip():
    from slab_engine import know_pools as P
    from slab_engine.know_ctrl import unalias
    assert unalias("阿芸在储藏室，老周在杂物间。") == "阿芸在杂物间，老周在杂物间。"
    assert all(a not in unalias("".join(P.ROOM_ALIAS.values())) for a in P.ROOM_ALIAS.values())


def _ctl_items():
    return generate_controls("dev", 8, 12900000)


def _ctl_items_big():
    """K6 的简单策略线按 n=24 验证集规模判（小样本方差大）。"""
    return generate_controls("val", 24, 14500000)


def test_controls_have_no_alias():
    """v6：所有控制题（现实 / 在场 / 完整）故事里都没有别名词。"""
    from slab_engine import know_pools as P
    aliases = set(P.ROOM_ALIAS.values())
    for it in _ctl_items():
        assert it["alias"] == "off"
        assert not any(a in it["story"] for a in aliases), it["id"]


def test_pres_options_are_main_words_and_k4():
    """v6：在场题 = 4 个房间主词，≥2 个出现在故事里（K4'）；金 = T 终态房间。"""
    from slab_engine import know_pools as P
    for it in _ctl_items():
        if it["ctl"] != "pres":
            continue
        assert all(o in P.ROOM_ALIAS for o in it["options"])
        assert sum(1 for o in it["options"] if o in it["story"]) >= 2
        assert it["options"][it["gold"]] in it["story"]


def test_E_full_mixes_violation_and_clean():
    gold = [it["options"][it["gold"]] for it in _ctl_items() if it["type"] == "E" and it["ctl"] == "full"]
    assert gold.count("都没有穿帮") == 4 and len(gold) == 8


def test_claude_retry_keeps_first_raw(monkeypatch, tmp_path):
    from slab_engine import know_eval as E
    outs = iter([dict(raw="乱码", in_tok=1, out_tok=1, cost_usd_list=.1), dict(raw="B", in_tok=1, out_tok=1, cost_usd_list=.1)])
    monkeypatch.setitem(E.CALL, "claude", lambda c, it: next(outs))
    it = dict(id="x", story="s", question="q", options=OPTS, gold=1)
    E.run_config("opus", [it], tmp_path, runs=1, workers=1)
    r = json.loads(open(tmp_path / "opus.jsonl").readline())
    assert r["first_raw"] == "乱码" and r["raw"] == "B" and r["attempts"] == 2 and r["parsed"]["idx"] == 1
    assert E.reparse(tmp_path / "opus.jsonl", [it], first=True)[1]["x"] is None
    assert E.reparse(tmp_path / "opus.jsonl", [it])[1]["x"] == 1


def test_pres_options_exactly_two_seen_in_story():
    from slab_engine import know_ctrl as C
    its = _ctl_items_big()
    assert all(r["ok"] for r in C.check_controls(its))
    for it in its:
        if it["ctl"] == "pres":
            assert sum(1 for o in it["options"] if o in it["story"]) >= 2
            assert it["options"][it["gold"]] in it["story"]


def test_pres_last_mentioned_option_is_never_gold():
    """外审 P1-1（reviewer）：在场题「故事里最后出现的选项」不是金（K5），金不是唯一出现的词；检查函数本身也报同一结论。"""
    from slab_engine import know_ctrl as C
    its = _ctl_items_big()
    assert all(r["ok"] for r in C.check_controls(its))
    for it in its:
        if it["ctl"] == "pres":
            s = it["story"]
            pos = {w: s.rfind(w) for w in it["options"] if w in s}
            assert max(pos, key=pos.get) != it["options"][it["gold"]]


# ───────────── v8（reviewer）：role 分表 ─────────────

def _cell_items(typ, tier, n, allok):
    out = []
    for p in range(n):
        for v in (0, 1):
            out.append(dict(id=f"{typ}{tier}-{p}-{v}", type=typ, tier=tier, pair=p, ver=v, gold=v))
    return out, {it["id"]: (it["gold"] if allok else 3) for it in out}


def test_v8_cell_role_mapping():
    assert [G.cell_role(t, k) for t, k in [("A", 0), ("D", 2), ("E", 1), ("DM", 1)]] == ["main"] * 4
    assert [G.cell_role(t, k) for t, k in [("B", 0), ("B", 2), ("C", 1), ("C", 2), ("AM", 1)]] == ["diag"] * 5  # coordinating agent：AM1 改 diag（r5 P0-1，表面底线 .5）
    assert G.cell_role("C", 0) == "dropped"


def test_v8_summarize_main_pools_only_main_cells():
    its, preds = [], {}
    for typ, tier, ok in [("A", 0, True), ("DM", 1, True), ("AM", 1, False), ("B", 0, False), ("C", 1, False), ("C", 0, False)]:
        a, b = _cell_items(typ, tier, 4, ok)
        its += a
        preds.update(b)
    s = summarize(its, preds)
    assert s["cells"]["DM1"]["role"] == "main" and s["cells"]["AM1"]["role"] == "diag" and s["cells"]["B0"]["role"] == "diag" and s["cells"]["C0"]["role"] == "dropped"
    assert s["main"]["cells"] == ["A0", "DM1"] and s["main"]["P_pooled"] == 1.0 and s["main"]["P_pooled_k_n"] == [8, 8]
    assert s["diag"]["cells"] == ["AM1", "B0", "C1"] and s["diag"]["P_pooled"] == 0.0
    assert s["by_role"]["dropped"]["cells"] == ["C0"]
    # 二字母型按型字段分组：A 型表只含 A0，不吞 AM1
    assert set(s["types"]) == {"A", "AM", "B", "C", "DM"} and s["types"]["A"]["P"] == 1.0
