"""exp010 夹具：python -m pytest _build/order/test_order.py（走 本机排队锁（可省） 之外也很快，<10 秒）"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(Path(__file__).parents[2] / "engine"))
import gen, replay, gates, scan, judge, check_replay
from slab_engine.implicit_stats import parse_answer

def test_replayer_matches_ledger_and_pair_assertions():
    for n in (3, 6, 10):
        for p in gen.gen_set(n, 10, 321 + n)[0]:
            assert not check_replay.check_pair(p)
            xs = p["ctx"]["xs"]
            assert p["x"]["gold"] != p["y"]["gold"]                     # 本阶金标翻转
            assert p["x"]["gold_nm1"] == p["y"]["gold_nm1"]            # n-1 阶不翻
            assert p["x"]["reality"] == p["y"]["reality"]              # 现实不翻
            sx, sy = p["x"]["story"].split("。"), p["y"]["story"].split("。")
            assert sum(a != b for a, b in zip(sx, sy)) == 1 and len(sx) == len(sy)   # 只改一个事件
            assert p["x"]["question"] == p["y"]["question"] and p["opts"]

def test_shortcut_selfcheck_zero():
    ps = gen.gen_set(5, 12, 99)[0]
    b = gates.baselines(ps)
    assert b["answer_reality"] == 0 and b["answer_nm1_gold"] == 0 and b["always_first"] == 0

def test_scan_catches_explicit_perception():
    assert scan.scan("甲看见了这次挪动。") and scan.scan("乙知道东西在哪。") and not scan.scan("甲趴在门外，透过钥匙孔往里看着。")
    for p in gen.gen_set(4, 5, 7)[0]:
        assert not scan.scan(p["x"]["story"])

def test_replayer_rejects_foreign_sentence():
    import pytest
    p = gen.gen_set(3, 1, 5)[0][0]
    with pytest.raises(replay.ReplayError):
        replay.parse(p["x"]["story"] + "甲突然想起了什么。")

def test_truncated_garbage_is_parse_failure():  # exp006 opus 截字类输出：解析失败，计错
    for raw in ["佳 is inside the room, facing storage, sees the move. Answer A.", "<reasoning_effort>10</reasoning_effort>", "()", "пB", "ↄA", "_iv B"]:
        assert parse_answer(raw) is None
    assert parse_answer("B") == 1 and parse_answer("答案：A") == 0

def test_limit_rule():
    pt = {3: (12, 12), 4: (11, 12), 5: (8, 12), 6: (7, 12), 7: (12, 12)}
    ok = {n: True for n in pt}
    assert judge.limit(pt, ok, 3)[:2] == (5, "稳定掉分")
    pt[6] = (11, 12)
    assert judge.limit(pt, ok, 3)[:2] == (5, "单点下探，不稳")
    ok[5] = False
    assert judge.limit(pt, ok, 3)[0] is None
