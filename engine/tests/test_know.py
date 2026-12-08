"""exp023 新模块单测：账本 / 出题器 / 门 / 规则组。"""
import pytest

from slab_engine import know_pools as P
from slab_engine.know_gates import ALLBAD, run_gates, s16_pools
from slab_engine.know_gen import TYPES, generate_cell
from slab_engine.know_ledger import (KEvent, LedgerError, certificate_ok, enumerate_paths, replay_equal,
                                     simulate_k, witness_set)
from slab_engine.know_rules import score_cell

CH = ["甲", "乙", "丙"]


def _base():
    return [KEvent("place", actor="甲", room="R1"), KEvent("place", actor="乙", room="R1"),
            KEvent("place", actor="丙", room="R2")]


def test_reveal_witness_and_left():
    ev = _base() + [KEvent("reveal", actor="甲", room="R1", info="i", val="x")]
    led = simulate_k(CH, ev)
    assert led.know["乙"]["i"]["val"] == "x" and "i" not in led.know["丙"]
    assert {b["who"] for b in led.blocks} == {"丙"}
    assert witness_set(led, "i") == {"甲", "乙"}


def test_tell_remote_undelivered_and_face():
    ev = _base() + [KEvent("reveal", actor="甲", room="R1", info="i", val="x"),
                    KEvent("tell", actor="甲", room="R3", info="i", val="x", audience=("丙",), channel="remote")]
    led = simulate_k(CH, ev)
    assert "i" not in led.know["丙"]
    assert any(b["reason"] == "undelivered" for b in led.blocks)
    ev2 = _base() + [KEvent("reveal", actor="甲", room="R1", info="i", val="x"),
                     KEvent("goto", actor="丙", room="R1"),
                     KEvent("tell", actor="甲", room="R1", info="i", val="x", audience=("丙",))]
    led2 = simulate_k(CH, ev2)
    assert led2.know["丙"]["i"]["via"] == "told" and led2.know["丙"]["i"]["hops"] == 1


def test_lie_is_fabricated_and_ignorant_blocked():
    ev = _base() + [KEvent("goto", actor="丙", room="R1"),
                    KEvent("tell", actor="甲", room="R1", info="i", val="x", audience=("丙",), lie=True)]
    led = simulate_k(CH, ev)
    assert led.know["丙"]["i"]["fabricated"]
    ev2 = _base() + [KEvent("goto", actor="丙", room="R1"),
                     KEvent("tell", actor="甲", room="R1", info="i", val="x", audience=("丙",))]
    led2 = simulate_k(CH, ev2)
    assert "i" not in led2.know["丙"] and led2.blocks[-1]["reason"] == "speaker_ignorant"


def test_invalid_events_raise():
    with pytest.raises(LedgerError):
        simulate_k(CH, _base() + [KEvent("reveal", actor="丙", room="R1", info="i", val="x")])
    with pytest.raises(LedgerError):
        simulate_k(CH, _base() + [KEvent("tell", actor="甲", room="R2", info="i", val="x", audience=("丙",))])


def test_enumerator_matches_blocks_and_replay():
    ev = _base() + [KEvent("reveal", actor="甲", room="R1", info="i", val="x"),
                    KEvent("tell", actor="甲", room="R3", info="i", val="x", audience=("丙",), channel="remote")]
    led = simulate_k(CH, ev)
    ok, k = certificate_ok(led, CH, ev, "i")
    assert ok and k == 2 and replay_equal(CH, ev)
    assert enumerate_paths(CH, ev, "i") == {(3, "丙"), (4, "丙")}


def test_pools_disjoint_and_templates_clean():
    assert s16_pools()["ok"]
    for tpl in (P.PLACE + P.GOTO + P.REVEAL_F + P.REVEAL_L + P.CHANGE_L + P.TELL_FACE + P.TELL_REMOTE + P.RUMOR_F
                + P.RUMOR_L + P.AMBIENT + P.REVEAL_F_NOACT):
        assert not any(w in tpl for w in ALLBAD), tpl
    for pool in (P.PLACE, P.GOTO, P.REVEAL_F, P.REVEAL_L, P.CHANGE_L, P.TELL_FACE, P.TELL_REMOTE, P.RUMOR_F,
                 P.RUMOR_L, P.AMBIENT):
        assert len(pool) >= 6


@pytest.mark.parametrize("typ", TYPES)
@pytest.mark.parametrize("tier", [0, 2])
def test_generator_pairs_valid(typ, tier):
    pairs, bs = generate_cell(typ, tier, 16, 7)
    assert len(pairs) == 16
    for a, b in pairs:
        assert a["gold_label"] != b["gold_label"]
        assert a["options"][a["gold"]] == a["gold_label"] and len(set(a["options"])) == 4
        assert len(a["sents"]) == len(b["sents"])
    res = run_gates(typ, pairs, bs)
    byname = {g["name"].split("(")[0].split(" ")[0]: g for g in res}
    assert byname["G-ledger-1/2/3"]["ok"] and byname["G-ledger-4"]["ok"]
    assert byname["S3"]["ok"] and byname["S4"]["ok"]


def test_generator_deterministic():
    a, _ = generate_cell("D", 1, 4, 3)
    b, _ = generate_cell("D", 1, 4, 3)
    assert [x["story"] for p in a for x in p] == [x["story"] for p in b for x in p]


def test_rules_score_runs():
    pairs, _ = generate_cell("A", 0, 16, 5)
    out, b, br = score_cell("A", pairs)
    assert 0 <= b <= 1 and {o["rule"] for o in out} >= {"pos0", "random", "authority"}


def test_room_alias_pool_rules():
    """v5 改动 #1：每房间 ≥2 表面词；场景内表面词互不为子串；同房间两词无共同二字组；无禁用词。"""
    for split in ("dev", "val", "sealed"):
        for _, rooms in P.SCENES[split]:
            ws = [w for r in rooms for w in P.ROOM_SURF[r]]
            assert all(len(P.ROOM_SURF[r]) >= 2 for r in rooms)
            assert not [(a, b) for a in ws for b in ws if a != b and a in b]
            for r in rooms:
                a, b = P.ROOM_SURF[r][:2]
                assert not ({a[i:i + 2] for i in range(len(a) - 1)} & {b[i:i + 2] for i in range(len(b) - 1)})
                assert not any(w in a + b for w in ALLBAD)


@pytest.mark.parametrize("typ", TYPES)
def test_alias_render_matches_ledger(typ):
    """账本 ↔ 渲染一致：G-alias 全过；v6 取消别名——故事里一个别名词都不出现，每个房间只用主词。"""
    from slab_engine.know_gates import g_alias
    pairs, bs = generate_cell(typ, 1, 24, 11)
    assert g_alias(pairs, bs)["ok"]
    aliases = set(P.ROOM_ALIAS.values())
    for its in pairs:
        for it in its:
            assert not any(a in it["story"] for a in aliases), it["id"]


@pytest.mark.parametrize("tier,hops", [(0, 0), (1, 1), (2, 2)])
def test_D_v5_knobs(tier, hops):
    """v5 改动 #2：D 三档 = 亲见 / 一跳转述 / 两跳转述；转述句不写值；金 = 转述链源头手里的值，两版只差一个房间词。"""
    from slab_engine.know_gen import D_TIERS
    assert D_TIERS[tier]["hops"] == hops and D_TIERS[tier]["m"] == (2 if tier == 0 else 3)
    pairs, bs = generate_cell("D", tier, 12, 13)
    for its, b in zip(pairs, bs):
        assert b["meta"]["hops"] == hops
        for ver in (0, 1):
            led = simulate_k(b["chars"], b["_events"][ver])
            g = led.know[b["T"]]["I"]
            assert g["val"] == its[ver]["gold_label"]
            assert g["via"] == ("witness" if hops == 0 else "told") and g["hops"] == hops
        if hops:
            for e in b["_events"][0]:
                if e.tag == "relay":
                    assert e.val == ""  # 内容不写进故事
        assert sum(1 for x, y in zip(its[0]["sents"], its[1]["sents"]) if x != y) <= 2


def test_cells_drop_C0_outside_dev():
    from slab_engine.know_gen import cells
    assert ("C", 0) in cells("dev") and ("C", 0) not in cells("val") and ("C", 0) not in cells("sealed")
    assert len(cells("dev")) == 17 and len(cells("val")) == 16  # v8：+ 二阶两格 AM1 / DM1


@pytest.mark.parametrize("tier", [0, 1, 2])
def test_D_gold_not_reality_heavy(tier):
    """外审 P1-1：D 金 = 现实占比 ≤ .35（门 S8-D），且金落点三类（初值 / 中间值 / 终值）都出现。"""
    from slab_engine.know_gates import g_d_reality
    pairs, bs = generate_cell("D", tier, 40, 17)
    r = g_d_reality(pairs, bs)
    assert r["ok"], r["detail"]
    assert all(k in r["detail"] for k in ("初值", "终值"))


def test_alias_no_cross_room_bigram_in_scene():
    """外审 P2-2：同一场景内，不同房间的任意两个表面词无共同二字组。"""
    def bg(w):
        return {w[i:i + 2] for i in range(len(w) - 1)}
    for split in ("dev", "val", "sealed"):
        for _, rooms in P.SCENES[split]:
            for i, r1 in enumerate(rooms):
                for r2 in rooms[i + 1:]:
                    for a in P.ROOM_SURF[r1]:
                        for b in P.ROOM_SURF[r2]:
                            assert not (bg(a) & bg(b)), (a, b)


# ---- reviewer（v7 改动 #2）每条修复一条单测 ----
def _gates(typ, tier, n=24, seed=61):
    pairs, bs = generate_cell(typ, tier, n, seed)
    return pairs, bs, {r["name"]: r for r in run_gates(typ, pairs, bs)}


@pytest.mark.parametrize("tier", [0, 1, 2])
def test_wkw7_C_chain_unique_gold_is_root_and_fab_not_real(tier):
    """P0-2：C 链路径唯一、金=链根（或「源头没人亲眼见到」）、编造内容不与真实放置重合。"""
    pairs, bs, res = _gates("C", tier)
    g = [r for k, r in res.items() if k.startswith("G-C-unique")]
    assert g and g[0]["ok"], g
    from slab_engine.know_gen import NONE_C
    assert any(it["gold_label"] == NONE_C for its in pairs for it in its)  # 编造题确实存在


def test_wkw7_chain_unique_rejects_double_upstream():
    """chain_unique 负例：T 对同一内容有两次获得（两个上游 / 多次）→ 路径不唯一；单来源链 → 唯一。"""
    from slab_engine.know_gen import chain_unique
    ev = [KEvent("place", actor="甲", room="R1"), KEvent("place", actor="乙", room="R2"),
          KEvent("place", actor="丙", room="R3"),
          KEvent("goto", actor="乙", room="R1"),
          KEvent("reveal", actor="甲", room="R1", info="i", val="x"),
          KEvent("tell", actor="甲", room="R1", info="i", val="x", audience=("乙",))]
    led = simulate_k(CH, ev)
    assert chain_unique(led, "i", "乙", ev) is False  # 乙先在场后又被告知：两次获得
    ev1 = [e for e in ev[:3]] + [KEvent("reveal", actor="甲", room="R1", info="i", val="x"),
                                 KEvent("tell", actor="甲", room="R2", info="i", val="x", audience=("乙",), channel="remote")]
    led1 = simulate_k(CH, ev1)
    assert chain_unique(led1, "i", "乙", ev1) is True  # 单次获得、来源只有甲的亲见


@pytest.mark.parametrize("tier", [0, 1, 2])
def test_wkw7_B_every_tell_sentence_is_public(tier):
    """P0-3：账本「同屋都听见」，渲染的每条 tell 句必须是公开读法。"""
    from slab_engine.know_gates import PUBLIC_RX
    pairs, bs, res = _gates("B", tier)
    g = [r for k, r in res.items() if k.startswith("G-B-public")]
    assert g and g[0]["ok"], g
    for its in pairs:
        for it in its:
            for s, k in zip(it["sents"], it["skinds"]):
                if k == "tell":
                    assert PUBLIC_RX.search(s), s


@pytest.mark.parametrize("typ", ["A", "B", "D"])
def test_wkw7_filler_never_writes_true_or_gold_value(typ):
    """P0-1 / P2：A 流言不写真值；D「旧条子」不写金值。"""
    for tier in (0, 1, 2):
        pairs, bs, res = _gates(typ, tier)
        g = [r for k, r in res.items() if k.startswith("G-filler")]
        assert g and g[0]["ok"], g
    for its, b in zip(*generate_cell(typ, 1, 24, 61)):
        for ver in (0, 1):
            ev = b["_events"][ver]
            fills = [e.text for e in ev if e.kind == "filler" and e.tag == "distractor" and e.text not in P.AMBIENT]
            if typ in ("A", "B"):  # B：外审 P0-3，流言/旧通知不写宣布值
                vals = {e.val for e in ev if e.info == "I" and e.val}
                assert not any(v in t for t in fills for v in vals)
            else:  # D：外审 P0-2，任一流言模板都不写金值
                assert not any(its[ver]["gold_label"] in t for t in fills)


def test_wkw7_new_C_rules_registered_and_below_breach_line():
    """P0-2 新规则：最早放置者 / 最后讲给 T 的人，必须在规则组里，且平均正确率远低于击穿线。"""
    from slab_engine.know_rules import score_cell
    pairs, _ = generate_cell("C", 1, 40, 50)
    out, _b, _br = score_cell("C", pairs)
    acc = {r["rule"]: r["pair"] for r in out}
    assert "earliest_placer" in acc and "last_to_target" in acc
    assert acc["earliest_placer"] < .6 and acc["last_to_target"] < .6


def test_wkw7_C_conjunctive_rules_below_line():
    """外审 P0-1：首条 tell 合取规则、首个讲者是否放置过，成对正确率都远低于击穿线（C1/C2）。"""
    from slab_engine.know_rules import score_cell
    for tier in (1, 2):
        pairs, _ = generate_cell("C", tier, 40, 50)
        out, _b, br = score_cell("C", pairs)
        acc = {r["rule"]: r["pair"] for r in out}
        assert acc["first_tell_conj"] < .3 and acc["first_teller_placed"] < .3, acc
        assert not br, br


# ───────────── v8（reviewer）：二阶两格 AM（A2 格）/ DM（D2 格）、有效阶门、S2/S7、role ─────────────
from slab_engine import know_gen as G  # noqa: E402
from slab_engine.know_gates import g_order, s2_s7  # noqa: E402
from slab_engine.know_ledger import belief2, meta_knows  # noqa: E402
from slab_engine.know_rules import PT_RULES, TYPE_RULES  # noqa: E402


@pytest.fixture(scope="module")
def second():
    return {t: G.generate_cell(t, 1, 40, 50, "dev") for t in G.SECOND}


def test_v8_cells_append_second_after_original():
    dev, val = G.cells("dev"), G.cells("val")
    assert dev[:15] == [(t, k) for t in TYPES for k in (0, 1, 2)] and dev[15:] == [("AM", 1), ("DM", 1)]
    assert len(val) == 16 and val[-2:] == [("AM", 1), ("DM", 1)] and ("C", 0) not in val


def test_v8_belief2_only_counts_witnessed_gains():
    ev = [KEvent("place", actor="甲", room="R1"), KEvent("place", actor="乙", room="R1"), KEvent("place", actor="丙", room="R1"),
          KEvent("reveal", actor="丙", room="R1", info="i", val="c0"), KEvent("goto", actor="甲", room="R2"),
          KEvent("change", actor="丙", room="R1", info="i", val="c1")]
    led = simulate_k(CH, ev)
    assert led.know["乙"]["i"]["val"] == "c1" and belief2(led, "甲", "乙", "i") == "c0"
    assert belief2(led, "乙", "丙", "i") == "c1" and belief2(led, "甲", "甲", "x") is None


@pytest.mark.parametrize("typ", ["AM", "DM"])
def test_v8_pair_differs_only_in_x_witnessing_ygain(second, typ):
    """翻转只动「X 在不在 Y 获得那步的屋里」：两版 Y 的一阶相同、Y 获得那步 X 在场与否相反。"""
    pairs, bs = second[typ]
    for its, b in zip(pairs, bs):
        assert its[0]["proxy"]["fo"] == its[1]["proxy"]["fo"]
        seen = []
        for ver in (0, 1):
            led = simulate_k(b["chars"], b["evs"][ver])
            if typ == "AM":  # AM：Y 的最后一次获得（= meta_knows 看的那次；Y 走的版 1 里是垫块）
                g = [x for x in led.gains if x["who"] == b["T"] and x["info"] == "I"][-1:]
            else:  # DM：Y 在 e1 的那次获得（belief2 看的是 X 亲见的最后一次）
                g = [x for x in led.gains if x["who"] == b["T"] and b["evs"][ver][x["step_idx"]].tag == "ygain"]
            seen.append(b["X"] in g[0]["witnesses"])
        assert seen == [True, False]


def test_v8_AM_gold_is_meta_knows(second):
    pairs, bs = second["AM"]
    for its, b in zip(pairs, bs):
        for ver in (0, 1):
            led = simulate_k(b["chars"], b["evs"][ver])
            want = b["opts"][0] if meta_knows(led, b["X"], b["T"], "I") else b["opts"][1]
            assert its[ver]["gold_label"] == want and its[ver]["observer"] == b["X"]


def test_v8_DM_gold_is_belief2_and_includes_unseen_update(second):
    pairs, bs = second["DM"]
    unseen = 0
    for its, b in zip(pairs, bs):
        for ver in (0, 1):
            led = simulate_k(b["chars"], b["evs"][ver])
            assert its[ver]["gold_label"] == belief2(led, b["X"], b["T"], "I")
            unseen += its[ver]["gold_label"] != led.know[b["T"]]["I"]["val"]
    assert unseen > 0  # 含「Y 已更新、X 没看见」的版


@pytest.mark.parametrize("typ", ["AM", "DM"])
def test_v8_effective_order_gate_passes(second, typ):
    g = g_order(*second[typ])
    assert g["ok"], g


def test_v8_effective_order_gate_rejects_first_order_cell():
    its = [[dict(gold_label="x", proxy=dict(fo="x")), dict(gold_label="x", proxy=dict(fo="x"))] for _ in range(4)]
    assert not g_order(its, [None] * 4)["ok"]  # 二阶金恒 = 一阶金 → 不认证
    its2 = [[dict(gold_label="a", proxy=dict(fo="x")), dict(gold_label="x", proxy=dict(fo="y"))] for _ in range(4)]
    assert not g_order(its2, [None] * 4)["ok"]  # 两版一阶不同 → 不认证


@pytest.mark.parametrize("typ", ["AM", "DM"])
def test_v8_second_order_rules_registered_no_breach(second, typ):
    assert {"first_order_proxy", "x_own_proxy"} <= set(TYPE_RULES[typ])
    if typ == "AM":
        assert {"x_present_any", "coloc_ever", "coloc_end", "coloc_end_inv"} <= set(TYPE_RULES["AM"])
    else:
        assert {"reality_proxy", "y_track", "x_track", "shared_first"} <= set(TYPE_RULES["DM"])
    out, b, br = score_cell(typ, second[typ][0])
    assert br == []
    pair = {o["rule"]: o["pair"] for o in out}
    assert pair["first_order_proxy"] == 0 and pair["x_own_proxy"] == 0
    assert pair[next(iter(PT_RULES[typ]))] == 1.0  # 全程追踪可解（构念本身，只报告）


@pytest.mark.parametrize("typ", ["AM", "DM"])
def test_v8_second_order_all_gates_pass(second, typ):
    gs = run_gates(typ, *second[typ])
    assert all(g["ok"] for g in gs), [g for g in gs if not g["ok"]]
    names = " ".join(g["name"] for g in gs)
    assert "G-order" in names and "S2/S7" in names


def test_v8_s2s7_C_structural_late_not_applicable():
    pairs, bs = generate_cell("C", 1, 40, 50)
    g = s2_s7(pairs, bs, "C")
    assert "不适用" in g["detail"] and g["ok"]


def test_v8_s2s7_C0_report_only():
    pairs, bs = generate_cell("C", 0, 40, 50)
    assert "C0 已弃" in s2_s7(pairs, bs, "C")["name"]


def test_v8_s2s7_wired_into_run_gates_all_types():
    for t in TYPES:
        pairs, bs = generate_cell(t, 1, 10, 50)
        assert any("S2/S7" in g["name"] for g in run_gates(t, pairs, bs))


# ───────────── v8 外审 r1 复修：时点互换翻转（P0-1/P0-2）、垫块同型、捷径探针计入击穿（P1-1/P1-2） ─────────────
from slab_engine.know_rules import _leave_idx, _track  # noqa: E402


@pytest.mark.parametrize("typ", ["AM", "DM"])
def test_v8r_x_and_y_paths_identical_across_versions(second, typ):
    """（r2 后改）两版 X、Y 各自走过的房间序列都相同：区分两版只能靠两人行踪的相对时序，不能靠任何一人的房间词。"""
    pairs, _ = second[typ]
    for a, b in pairs:
        ta, tb = _track(a)[0], _track(b)[0]
        for who in (a["observer"], a["target"]):
            assert [r for s, k, r, c, l in ta if k == "goto" and c == who] == [r for s, k, r, c, l in tb if k == "goto" and c == who]


def test_v8r_am_four_ways_balanced_and_mover_sees_one(second):
    """AM（自查-3）：四种走法（X/Y 走 × 离开/进入）按题号均衡；两版里走的人在块内都恰好亲历一条话题事件，留下的人都亲历留下者屋那条。"""
    import collections
    pairs, bs = second["AM"]
    c = collections.Counter((its[0]["meta"]["mover"], its[0]["meta"]["way"]) for its in pairs)
    assert len(c) == 4 and max(c.values()) - min(c.values()) <= 1
    for its, b in zip(pairs, bs):
        mover = b["X"] if its[0]["meta"]["mover"] == "X" else b["T"]
        stayer = b["T"] if mover == b["X"] else b["X"]
        for ver in (0, 1):
            led = simulate_k(b["chars"], b["evs"][ver])
            blk = [i for i, e in enumerate(b["evs"][ver]) if e.tag in ("ygain", "decoy")]
            heard = lambda who: sum(any(x["who"] == who and x["step_idx"] == i for x in led.gains) for i in blk)
            assert heard(mover) == 1 and heard(stayer) == 1


def test_v8r_dm_sep_index_is_last_separation():
    """r2 P1-1：新 helper `_sep_idx` 取 X、Y 最后一次由同屋变不同屋，不落在 DM 的入场移动上。"""
    from slab_engine.know_rules import _sep_idx
    pairs, _ = generate_cell("DM", 1, 12, 50)
    for a, b in pairs:
        for it in (a, b):
            tr = _track(it)[0]
            j = _sep_idx(tr, it["observer"], it["target"])
            assert j is not None and tr[j][1] == "goto"
            assert all(not (r[1] == "goto" and r[3] in (it["observer"], it["target"])
                            and r[4].get(it["observer"]) == r[4].get(it["target"]) and r[2] != r[4].get(r[3]))
                       for r in tr[j + 1:])


@pytest.mark.parametrize("typ", ["AM", "DM"])
def test_v8r_swap_block_sentence_diff_and_no_distractor_inside(second, typ):
    pairs, bs = second[typ]
    for (a, b), bb in zip(pairs, bs):
        assert sum(x != y for x, y in zip(a["sents"], b["sents"])) <= 4
        sw = {id(e) for e in bb["swap"]}
        idx = [j for j, e in enumerate(bb["_events"][0]) if id(e) in sw]
        assert idx == list(range(idx[0], idx[0] + len(bb["swap"])))  # 块内连续，干扰没插进去


@pytest.mark.parametrize("typ", ["AM", "DM"])
def test_v8r_reviewer_shortcuts_are_S_and_fail(second, typ):
    names = dict(AM=["x_to_y_room", "pre_leave_speech", "post_leave_speech", "stay_len", "pre_leave_topic",
                     "sep_room_same", "x_only_order", "y_only_order", "phase_goto_run"],
                 DM=["first_goto_same", "pre_leave_cont", "pre_leave_obj", "ordinal_backoff"])[typ]
    assert set(names) <= set(TYPE_RULES[typ]) and not set(names) & set(PT_RULES[typ])
    out, b, br = score_cell(typ, second[typ][0])
    pair = {o["rule"]: o["pair"] for o in out}
    # 上限 1/4（单人追踪 / 序数回退的构造上限 = 有效随机线），40 对抽样给一点余量
    assert br == [] and all(pair[n] <= .3 for n in names), {n: pair[n] for n in names}
    assert "feasible_guess" in PT_RULES[typ] and pair["feasible_guess"] < .45


def test_v8r_render_stable_off_is_old_behaviour():
    """stable=False（原 15 格）与改动前逐字相同：同 seed 同事件 ⇒ 同句；stable=True 时模板只随事件内容变。"""
    pairs, bs = generate_cell("A", 1, 4, 50)
    for its, b in zip(pairs, bs):
        s0, _ = G.render(b["chars"], b["_events"][0], b["infos"], its[0]["tseed"])
        assert s0 == its[0]["sents"]
    e = [KEvent("place", actor="甲", room="R1"), KEvent("goto", actor="甲", room="R2"), KEvent("goto", actor="乙", room="R2")]
    a, _ = G.render(CH, e, {}, 7, stable=True)
    b2, _ = G.render(CH, [e[0], e[2], e[1]], {}, 7, stable=True)
    assert a[1] == b2[2] and a[2] == b2[1]


@pytest.mark.parametrize("typ", ["AM", "DM"])
def test_v8r_mid_distance_d_4_to_8(second, typ):
    """外审 r1 P2-2：二阶格 d（金所依赖的最后事件 → 问句）每题每版 ∈ [4,8]。"""
    pairs, bs = second[typ]
    assert all(4 <= G.dep_distance(it, b["evs"][it["ver"]]) <= 8 for its, b in zip(pairs, bs) for it in its)


# ───────────── v8 外审 r3 复修：AM 旁观者两屋各一（位置不可判）、DM 块内随机序 + 两条 J 垫块在 X 不去的屋、容器不跨屋 ─────────────
@pytest.mark.parametrize("typ", ["AM", "DM"])
def test_v8r3_reviewer_shortcuts_are_S_and_fail(second, typ):
    names = dict(AM=["bystander_room"], DM=["pre_sep_adjacent", "x_saw_other_change"])[typ]
    assert set(names) <= set(TYPE_RULES[typ]) and not set(names) & set(PT_RULES[typ])
    out, b, br = score_cell(typ, second[typ][0])
    pair = {o["rule"]: o["pair"] for o in out}
    assert br == [] and all(pair[n] <= .3 for n in names), {n: pair[n] for n in names}


def test_v8r3_am_bystander_in_both_rooms(second):
    """AM：互换块开始时获得屋与垫块屋各有旁观者（r4 起旁观者从 e0 走进去，不再开场就在屋里）。"""
    pairs, bs = second["AM"]
    for its, b in zip(pairs, bs):
        ev = b["evs"][0]
        rooms = {e.room for e in ev if e.tag in ("ygain", "decoy")}
        k = min(j for j, e in enumerate(ev) if e.tag in ("ygain", "decoy", "flip"))
        led = G.simulate_k(b["chars"], ev[:k])
        speakers = {e.actor for e in ev if e.tag in ("ygain", "decoy")}
        for r in rooms:
            assert {c for c, x in led.rooms.items() if x == r} - {b["X"], b["T"]} - speakers, r


def test_v8r3_dm_J_never_seen_by_X_and_block_order_varies(second):
    pairs, bs = second["DM"]
    orders = set()
    for its, b in zip(pairs, bs):
        for ver in (0, 1):
            led = simulate_k(b["chars"], b["evs"][ver])
            assert not any(x["who"] == b["X"] and x["info"] == "J" for x in led.gains)
            orders.add(tuple(e.tag for e in b["evs"][ver] if e.tag in ("ygain", "decoy")))
    assert len(orders) == 3  # 获得在 [垫,垫] 中的三个位置都出现


@pytest.mark.parametrize("split,start", [("dev", 50), ("val", 14000000)])
def test_v8r3_dm_containers_not_cross_room(split, start):
    import collections
    flat = lambda x: [y for v in x for y in (flat(v) if isinstance(v, (list, tuple)) else [v])]
    assert not set(flat(P.CONTAINERS_J.values())) & set(flat(P.CONTAINERS.values()))
    pairs, bs = generate_cell("DM", 1, 40, start, split)
    for b in bs:
        for ver in (0, 1):
            m = collections.defaultdict(set)
            for e in b["evs"][ver]:
                if e.kind in ("reveal", "change") and e.val:
                    m[e.val].add(e.room)
            assert all(len(v) == 1 for v in m.values()), m


# ───────────── v8 外审 r4 复修（coordinating agent 裁定）：AM 开场全员在 e0 且名单打乱、旁观者谁进哪屋随机、镜像旁观者使两屋提及数相等；DM cls3 尾段 Y 不在场 ─────────────
def test_v8r4_am_opening_all_e0_shuffled_and_bystanders_random(second):
    pairs, bs = second["AM"]
    firsts, gain_side = set(), set()
    for its, b in zip(pairs, bs):
        ev = b["evs"][0]
        places = [e for e in ev if e.kind == "place"]
        assert len(places) == len(b["chars"]) == 7
        rg_rd = {e.room for e in ev if e.tag in ("ygain", "decoy")}
        assert not {e.room for e in places} & rg_rd and len({e.room for e in places if e.actor != b["T"]}) == 1
        firsts.add(places[0].actor == b["chars"][0])
        rg = next(e.room for e in ev if e.tag == "ygain")
        gain_side.add(any(e.kind == "goto" and e.room == rg and e.actor == b["chars"][3] for e in ev))  # chars[3] = W
    assert firsts == {True, False} and len(gain_side) == 2  # 名单首位不固定；W、V 都当过获得屋的旁观者


def test_v8r4_am_room_mentions_balanced(second):
    """镜像旁观者 U：开场与移动句里获得屋、垫块屋的房间词提及数恒相等（全文多数屋判不出）。"""
    pairs, bs = second["AM"]
    for its, b in zip(pairs, bs):
        for ver in (0, 1):
            ev = b["evs"][ver]
            rg = next(e.room for e in ev if e.tag == "ygain")
            rd = next(e.room for e in ev if e.tag == "decoy")
            cnt = lambda r: sum(1 for e in ev if e.kind in ("place", "goto") and e.room == r)
            assert cnt(rg) == cnt(rd), (cnt(rg), cnt(rd))


def test_v8r4_am_no_distractor_between_announcement_and_block(second):
    """开场宣布 → 互换块之间只有移动句（干扰句挪到宣布之前），「分开前最后一句说话句」不再随干扰落点变。"""
    pairs, bs = second["AM"]
    for its, b in zip(pairs, bs):
        for ver in (0, 1):
            ev = b["evs"][ver]
            lo = next(j for j, e in enumerate(ev) if e is b["quiet"])
            hi = min(j for j, e in enumerate(ev) if e.tag in ("ygain", "decoy", "flip"))
            assert all(e.kind == "goto" for e in ev[lo + 1:hi])


def test_v8r4_reviewer_and_selfcheck_rules_registered_and_fail(second):
    names = [f"roster_{k}" for k in range(7)] + ["maj_mention", "maj_pregoto", "maj_occ", "pre_leave_topic", "bystander_room"]
    assert set(names) <= set(TYPE_RULES["AM"]) and not set(names) & set(PT_RULES["AM"])
    assert {"any2_coloc", "lex_room", "am_track"} <= set(PT_RULES["AM"])
    out, b, br = score_cell("AM", second["AM"][0])
    pair = {o["rule"]: o["pair"] for o in out}
    assert br == [] and all(pair[n] <= .3 for n in names), {n: pair[n] for n in names}
    assert pair["any2_coloc"] == 1.0


def test_v8r4_dm_cls3_tail_y_absent():
    """DM cls3：尾段 M 挪进 c2 时 Y 不在 e1（外审 r4 P1：原版 Y 在场，自然读法金不唯一）。"""
    import random
    seen = 0
    for s in range(60):
        b = G.build_DM(random.Random(s), 1, 3)
        for ev in b["evs"]:
            k = max(j for j, e in enumerate(ev) if e.kind == "change")
            led = G.simulate_k(b["chars"], ev[:k])
            assert led.rooms[b["T"]] != ev[k].room
            seen += 1
    assert seen == 120


def test_v8r4_pre_leave_topic_capped_at_block_end():
    """外审 r4 P2：pre_leave_topic 只在最后一条话题事件 +1 句之内找分开点，不落进尾巴移动。"""
    import inspect
    from slab_engine import know_rules as KR
    assert "cap = ts[-1] + 2" in inspect.getsource(KR.r_pre_leave_topic)


def test_v8r4_am_y_absent_from_opening_announcement(second):
    """Y 开场不在宣布那屋：Y 对 i 的获得只来自互换块（X 两版都听到宣布，Y 都没有）。"""
    pairs, bs = second["AM"]
    for its, b in zip(pairs, bs):
        for ver in (0, 1):
            led = G.simulate_k(b["chars"], b["evs"][ver])
            g = [x for x in led.gains if x["who"] == b["T"] and x["info"] == "I"]
            assert g and all(b["evs"][ver][x["step_idx"]].tag in ("ygain", "decoy") for x in g)
