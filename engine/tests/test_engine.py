"""判分器与账本的自检：账本答题器必须 100%；手写用例核对信念规则；成对两版只差一处。"""
from slab_engine import perturb
from slab_engine.gen import PAIR_TYPES, generate, make_pair
from slab_engine.gmat import generate_g
from slab_engine.pools import NAMES
from slab_engine.score import oracle, pair_scores
from slab_engine.shortcuts import RULES
from slab_engine.world import Event, World, simulate


def _w(events):
    return World("厨房", ["甲", "乙"], "钥匙", ["篮子", "盒子", "抽屉"], events, target="甲")


def test_belief_rules_by_hand():
    intro = Event("intro", actor="甲", obj="钥匙", dst="篮子")
    mv = Event("move", actor="乙", obj="钥匙", src="篮子", dst="盒子")
    msg = Event("msg", actor="乙", listener="甲", claim="抽屉")
    cases = [
        ([intro, Event("leave", actor="甲"), mv, Event("enter", actor="甲")], "篮子"),
        ([intro, mv], "盒子"),
        ([intro, Event("leave", actor="甲"), mv, msg, Event("recv", actor="甲")], "抽屉"),
        ([intro, Event("leave", actor="甲"), mv, msg, Event("miss", actor="甲")], "篮子"),
        ([intro, Event("leave", actor="甲"), Event("enter", actor="甲"), mv], "盒子"),
    ]
    for evs, want in cases:
        fin = simulate(_w(evs)).final
        assert fin["belief"]["甲"] == want, evs
        assert fin["loc"] == "盒子"


def test_oracle_is_perfect():
    items = generate(30, seed0=1)
    r = pair_scores(items, oracle)
    assert all(v == 1.0 for v in r.values()), r


def test_pairs_flip_and_share_options():
    for t in PAIR_TYPES + perturb.TYPES:
        maker = make_pair if t in PAIR_TYPES else perturb.make_pair
        for seed in range(20):
            b = [it for it in maker(seed, t) if it.get("main")]
            x, y = b
            assert x["answer"] != y["answer"]
            assert x["options"] == y["options"]
            assert x["question"] == y["question"]


def test_fixed_position_never_wins_a_pair():
    items = generate(30, seed0=2)
    assert pair_scores(items, RULES["first_option"])["ALL"] == 0.0


def test_no_sealed_family_emitted():
    assert all(it["split"] in ("dev", "val") for it in generate(30))


def test_strongest_shortcut_guard():
    """回归护栏：最强捷径（msg_received，忽略先后顺序）总体两版全对率不超过 0.45。"""
    items = generate(100, seed0=3)
    assert pair_scores(items, RULES["msg_received"])["ALL"] <= 0.35
    for name, fn in RULES.items():
        if name != "msg_received":
            assert pair_scores(items, fn)["ALL"] <= 0.30, name


def test_time_cause_space_by_hand():
    intro = Event("intro", actor="甲", obj="钥匙", dst="篮子")
    # 时间：叙述上「回来」在移动之后，但钟点更早 → 看见了
    evs = [intro, Event("leave", actor="甲", t=2), Event("move", actor="乙", obj="钥匙", src="篮子", dst="盒子", t=3),
           Event("enter", actor="甲", t=2.5)]
    assert simulate(_w(evs)).final["belief"]["甲"] == "盒子"
    # 空间：走到屋里另一处仍在场
    evs = [intro, Event("leave", actor="甲", place="in"), Event("move", actor="乙", obj="钥匙", src="篮子", dst="盒子")]
    assert simulate(_w(evs)).final["belief"]["甲"] == "盒子"
    # 因果：删去条件后，依赖它的移动不发生
    evs = [intro, Event("state", cond="坏"), Event("move", actor="乙", obj="钥匙", src="篮子", dst="盒子", cond="坏")]
    assert simulate(_w(evs), frozenset({"坏"})).final["loc"] == "篮子"
    assert simulate(_w(evs)).final["loc"] == "盒子"
    # 改果：没挪成
    evs = [intro, Event("move", actor="乙", obj="钥匙", src="篮子", dst="盒子", ok=False)]
    assert simulate(_w(evs)).final["loc"] == "篮子"


def test_shells_same_world_same_answer():
    """外壳只换写法：同一 seed 的外壳版与小说体答案、选项、账本完全一致；判分器 100%。"""
    for t in PAIR_TYPES:
        for seed in range(15):
            ref = make_pair(seed, t)
            for sh in ("chat", "log", "table"):
                got = make_pair(seed, t, shell=sh)
                assert [(i["qkind"], i["answer"], i["options"]) for i in got] == \
                       [(i["qkind"], i["answer"], i["options"]) for i in ref]
                assert all(i["shell"] == sh and i["story"] != r["story"] for i, r in zip(got, ref))
    items = generate(20, seed0=4, types=["see"], shells=("chat", "log", "table"))
    assert all(v == 1.0 for v in pair_scores(items, oracle).values())


def test_shell_shortcut_guard():
    items = generate(60, seed0=5, types=["see"], shells=("chat", "log", "table"))
    for sh in ("chat", "log", "table"):
        its = [i for i in items if i["shell"] == sh]
        assert pair_scores(its, RULES["msg_received"])["ALL"] <= 0.40, sh
        for name, fn in RULES.items():
            if name != "msg_received":
                assert pair_scores(its, fn)["ALL"] <= 0.30, (sh, name)


def test_gmat_sets():
    gs = generate_g(20)
    train = set(NAMES["train"])
    for g in gs:
        T = g["texts"]
        assert g["belief_fb"] != g["loc"] and g["split"] == "dev"
        assert g["target"] in train and not any(n in T["G+"] for n in NAMES["test"])
        assert 0.92 <= len(T["G+m"]) / len(T["G+"]) <= 1.08
        assert 0.92 <= len(T["G-"]) / len(T["G+"]) <= 1.08
        mind = ("以为", "心里想", "并不知道", "没有看到", "认定")
        assert any(w in T["G+m"] for w in mind)
        assert not any(w in T[k] for w in mind for k in ("G+", "G-", "G+e"))


def test_no_duplicate_items():
    from collections import Counter
    items = generate(30, seed0=6, shells=("chat", "log", "table"))
    c = Counter((i["story"], i["question"]) for i in items)
    assert max(c.values()) == 1
