"""exp013 有效阶数认证（arXiv 2610.17777 §3.1 的定义，三类题面各一个编码器）。

定义（论文 §3.1）：问句是信念链 q=[q1..qk]，前缀 p_j=[q1..qj]。对每个前缀独立地、对整段互动历史，
取「支持 p_j 的最新记录」的下标 s_j（该记录决定 p_j 视角下 x 的值）。有效阶 r = |{s_1..s_k}|；r==k 为满阶。
记录支持 p_1：q1 本人观察到该记录；支持 p_j(j>=2)：q1 是真实观察者，且每个后继者在「q_{j-1} 视角下」被认为在场/看得见
（论文：同组或沿有向观察链的下一组里被「实际或预设地」代表）。信念持续到被更新。初始状态对所有前缀都算支持。

本实现的对应：x = 物品位置；会改变 x 的记录 = 放物/挪动（place/move）事件，s_j = 支持 p_j 的最后一次放物/挪动的事件下标。
其余事件（进出、贴玻璃、喝水……）只改变谁在看（π），不改变 x（∆ 空）——论文的「idle gaps」。
三类编码器各自只回答一件事：「某次放物/挪动，是否支持前缀 j」，传播逻辑本文件自带（不调用各题集的 gold/simulate），
解析（文本 → 事件）借用各题集 replay.parse。selftest 里再用各题集的原金标做「编码核对」（论文附录 A 同款）。

用法：python certify.py --selftest
      from certify import certify_order, certify_trueorder, certify_hard
"""
import importlib.util, json, re, sys
from pathlib import Path

BUILD = Path(__file__).resolve().parent.parent
INIT = -1  # 「初始状态」伪记录：某前缀没有任何放物/挪动支持时落在这里（论文：初始状态对所有被问前缀都支持）


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _result(chain, s, locs, final_real):
    """s[j-1] = s_j；locs[j-1] = p_j 视角下的物品位置。返回认证结果。"""
    k = len(chain)
    s = [INIT if x is None else x for x in s]
    r = len(set(s))
    gold = locs[-1]
    return dict(
        k=k, s=s, r=r, full=(r == k), locs=locs, gold=gold,
        no_support=any(x == INIT for x in s),           # 某前缀只剩初始状态支持（应为 0，计数）
        coincide_prefix=any(gold is not None and gold == locs[j] for j in range(k - 1)),   # 答案与更短前缀的答案相同（论文：state match）
        coincide_reality=(gold == final_real),           # 答案与物品的实际最终位置相同
    )


# ───────────────────────── 题面一：exp010（钥匙孔/窗外/睡着…，感知动作公开或隐藏） ─────────────────────────
_order = None


def _order_mod():
    global _order
    if _order is None:
        _order = _load("recert_order_replay", BUILD / "order" / "replay.py")
    return _order


def certify_order(story, chain):
    """exp010 编码器。事件 e 支持前缀 j ⇔ 它是放物/挪动，且 q1 真实目击，且 j>=2 时 q_{j-1} 视角下 q_j 在看，且途中没有被隐藏动作截断。"""
    R = _order_mod()
    V = R._V
    cast, ev = R.parse(story)
    k = len(chain)
    actual = {p: True for p in cast}                      # 真实：谁此刻看得见屋里
    believed = [None] + [{p: True for p in cast} for _ in range(k)]  # believed[j][p]：q_j 视角下 p 是否在看
    s = [None] * k
    loc = [None] * k
    final_real = None
    for i, e in enumerate(ev):
        act = e["t"] == "act"
        t = V[e["tid"]] if act else None
        if act:
            obs = {e["actor"]} if not t["visible"] else {p for p in cast if actual[p] and p != e["actor"]} | {e["actor"]}
        else:
            obs = {p for p in cast if actual[p]}
        hidden = act and not t["visible"]                 # 隐藏动作（钥匙孔等）：别人看不见这个动作本身
        vis = [chain[0] in obs]                           # vis[j-1]：该事件是否进入 p_j 的视角
        for j in range(2, k + 1):
            vis.append(vis[-1] and believed[j - 1][chain[j - 1]] and not hidden)
        if not act:
            final_real = e["dest"]
            for j in range(k):
                if vis[j]:
                    s[j], loc[j] = i, e["dest"]
        elif t["sees"] is not None:
            new = bool(t["sees"])
            for j in range(1, k + 1):
                if vis[j - 1] and t["visible"]:
                    believed[j][e["actor"]] = new
            actual[e["actor"]] = new
    return _result(chain, s, loc, final_real)


# ───────────────────────── 题面二：exp011（走廊 + 单向玻璃，状态 R/H/HP，到走廊那刻一眼看清谁在贴） ─────────────────────────
_true = None


def _true_mod():
    global _true
    if _true is None:
        _true = _load("recert_true_replay", BUILD / "trueorder" / "replay.py")
    return _true


def _perceives(T, who, state, e):
    """who 在（所在视角世界图里的）状态 state 下，是否感知事件 e。本人动作总感知。"""
    if who == e["actor"]:
        return True
    if e["t"] == "move":
        return state in ("R", "HP")
    vt = T[e["tid"]]["visible_to"]
    if vt == "all":
        return True
    if vt == "room":
        return state in ("R", "HP")
    return state in ("H", "HP")  # corridor


def certify_trueorder(story, chain):
    """exp011 编码器。W[j] = q1 以为…q_j 以为 的各人状态图（W[0] 真实）。事件进入第 j 层 ⇔ 进入第 j-1 层且 q_j 在 W[j-1] 里的状态能感知它。"""
    R = _true_mod()
    T = R.T
    cast, locs, ev = R.parse(story)
    k = len(chain)
    W = [{p: "R" for p in cast} for _ in range(k + 1)]
    s = [None] * (k + 1)
    loc = [None] * (k + 1)
    final_real = None
    for i, e in enumerate(ev):
        aware = [True] + [False] * k
        for j in range(1, k + 1):
            if not aware[j - 1]:
                break
            aware[j] = _perceives(T, chain[j - 1], W[j - 1][chain[j - 1]], e)
        if e["t"] == "move":
            final_real = e["dest"]
            for j in range(k + 1):
                if aware[j]:
                    s[j], loc[j] = i, e["dest"]
            continue
        t = T[e["tid"]]
        if t["to"] is None:
            continue
        old = [dict(w) for w in W]
        for j in range(k + 1):
            if aware[j]:
                W[j][e["actor"]] = t["to"]
        if t["arrive_H"]:  # 到走廊那一刻，一眼看清走廊里每个人是否贴玻璃（取上一层视角下的值）
            for j in range(1, k + 1):
                if aware[j] and e["actor"] == chain[j - 1]:
                    for q in cast:
                        if q != e["actor"] and old[j - 1][q] in ("H", "HP"):
                            W[j][q] = old[j - 1][q]
    return _result(chain, s[1:], loc[1:], final_real)


# ───────────────────────── 题面三：exp005 h1（每次挪动显式写出谁看着 / 在门外 / 背对着没看） ─────────────────────────
def certify_hard(story, chain, obj, chars):
    """exp005 编码器。目击名单显式给出：q1 知道每次挪动谁看见了，所以事件支持 p_j ⇔ q1..q_j 都目击了它（挪动者本人算目击）。
    只追踪问句里的那件物品 obj；别的物品的挪动与 x 无关。"""
    present = set(chars)
    k = len(chain)
    s = [None] * k
    loc = [None] * k
    final_real = None
    idx = 0
    n_mention = 0
    mv = re.compile(rf"把{re.escape(obj)}(?:从(.+?)里拿出来，)?放进了(.+?)里")
    for sent in story.split("。"):
        if not sent:
            continue
        if "走出了" in sent:
            for c in chars:
                if c in sent.split("走出了")[0]:
                    present.discard(c)
        if "回到了" in sent:
            for c in chars:
                if c in sent.split("回到了")[0]:
                    present.add(c)
        m = mv.search(sent)
        if ("把" + obj) in sent:
            n_mention += 1
            assert m, "含「把{obj}」但正则未匹配: " + sent   # 评审①：不许静默漏句
        if not m:
            continue
        mover = sent.split("把")[0].split("，")[-1]
        if "挪的时候" in sent:
            tail = sent.split("挪的时候")[1]
            wit = {c for c in chars if re.search(re.escape(c) + "(?:也)?看着", tail)} | {mover}
        elif "大家都看着" in sent:
            wit = set(chars)
        else:
            wit = set(present) | {mover}
        final_real = m.group(2)
        for j in range(1, k + 1):
            if all(c in wit for c in chain[:j]):
                s[j - 1], loc[j - 1] = idx, m.group(2)
        idx += 1
    return _result(chain, s, loc, final_real)


# ───────────────────────── 自测 ─────────────────────────
def _order_story(events):
    return "客厅里有电视柜、收纳篮、储物箱三个存放处。甲、乙、丙、丁都在屋里。" + "".join(e + "。" for e in events)


def _true_story(events):
    v = json.load(open(BUILD / "trueorder" / "vocab.json"))
    setup = v["setup"].format(scene="教室", locs="储物柜、书包、铁皮柜、纸盒")
    return setup + "甲、乙、丙、丁都在屋里。" + "".join(e + "。" for e in events)


def selftest(real_data=True):
    bad = []

    def eq(name, got, want):
        if got != want:
            bad.append(f"{name}: got {got} want {want}")

    # 手算 1（exp010 面）：链 [甲,乙,丙]。
    # 0 放→电视柜（人人看见）；1 丙离开；2 挪→收纳篮（丙不在）；3 乙离开；4 挪→储物箱（乙、丙都不在）。
    # 事件 4：甲看见 → s1=4；乙已被甲看着离开 → 不进 p2；事件 2：甲看见且甲知乙在看 → s2=2；丙已离开 → p3 只剩事件 0。
    A = _order_story(["丁把糖果放进了电视柜里", "丙离开了屋子，并关上了房门", "丁把糖果从电视柜里拿出来，放进了收纳篮里",
                      "乙离开了屋子，并关上了房门", "丁把糖果从收纳篮里拿出来，放进了储物箱里"])
    a = certify_order(A, ["甲", "乙", "丙"])
    eq("手算1 s", a["s"], [4, 2, 0]); eq("手算1 r", a["r"], 3); eq("手算1 full", a["full"], True)
    eq("手算1 locs", a["locs"], ["储物箱", "收纳篮", "电视柜"]); eq("手算1 coincide", (a["coincide_prefix"], a["coincide_reality"]), (False, False))
    # 手算 2：无人离场，只挪一次。三层都由事件 1 支持 → r=1，答案 = 现实。
    B = _order_story(["丁把糖果放进了电视柜里", "丁把糖果从电视柜里拿出来，放进了收纳篮里"])
    b = certify_order(B, ["甲", "乙", "丙"])
    eq("手算2 s", b["s"], [1, 1, 1]); eq("手算2 r", b["r"], 1); eq("手算2 full", b["full"], False)
    eq("手算2 coincide", (b["coincide_prefix"], b["coincide_reality"]), (True, True))
    # 手算 3（idle gap）：丙离开后再挪一次；乙/丙之间无差别事件。s=(2,2,0) → r=2，p1 与 p2 塌成同一事件。
    C = _order_story(["丁把糖果放进了电视柜里", "丙离开了屋子，并关上了房门", "丁把糖果从电视柜里拿出来，放进了收纳篮里"])
    c = certify_order(C, ["甲", "乙", "丙"])
    eq("手算3 s", c["s"], [2, 2, 0]); eq("手算3 r", c["r"], 2)
    # 隐藏动作：钥匙孔（隐藏）不被别人看见，也不改变别人眼中的在场表。乙趴门外看（隐藏）后，甲眼里乙仍在场。
    H = _order_story(["丁把糖果放进了电视柜里", "乙离开了屋子，并关上了房门", "乙趴在门外，透过钥匙孔往里看着", "丁把糖果从电视柜里拿出来，放进了收纳篮里"])
    h = certify_order(H, ["甲", "乙"])
    eq("手算4(钥匙孔) s", h["s"], [3, 0]); eq("手算4 r", h["r"], 2)

    # 手算 5（exp011 面）：同构于手算 1。乙/丙先后走到走廊，每次开门人人知道；挪动时走廊里的人看不到屋里。
    D = _true_story(["丁把哨子放进了书包里", "丙走出屋子，来到门外的走廊上，随手带上了门", "丁把哨子从书包里拿出来，放进了铁皮柜里",
                     "乙走出屋子，来到门外的走廊上，随手带上了门", "丁把哨子从铁皮柜里拿出来，放进了纸盒里"])
    d = certify_trueorder(D, ["甲", "乙", "丙"])
    eq("手算5 s", d["s"], [4, 2, 0]); eq("手算5 r", d["r"], 3); eq("手算5 locs", d["locs"], ["纸盒", "铁皮柜", "书包"])
    # 手算 6（exp011 面）：乙走到走廊、贴玻璃看屋里，但甲没看见乙贴玻璃（甲在屋里，贴玻璃只有走廊里的人感知到）
    # → 乙「在屋外」的状态在甲眼里仍是 H，挪动不进 p2。s=(3,0)。
    E = _true_story(["丁把哨子放进了书包里", "乙走出屋子，来到门外的走廊上，随手带上了门", "乙凑到门上的单向玻璃前，盯着屋里",
                     "丁把哨子从书包里拿出来，放进了铁皮柜里"])
    e = certify_trueorder(E, ["甲", "乙"])
    eq("手算6 s", e["s"], [3, 0]); eq("手算6 r", e["r"], 2)

    # 手算 7（exp005 面）：显式目击名单。链 [甲,乙,丙]：事件 1 目击 {丁,甲,乙}，事件 2 目击 {丁,甲,丙}。
    # s1=2（甲看见最后一次）；s2=1（甲乙都看见的最后一次）；s3=0（只有初次放物人人看见）。
    G = ("办公室里，甲、乙、丙和丁都在，甲把胶带放进了抽屉里，把订书机放进了保险箱里，大家都看着。"
         "丁把胶带从抽屉里拿出来，放进了文件柜里，挪的时候甲看着，乙看着，丙在门外。"
         "丁把订书机从保险箱里拿出来，放进了收纳盒里，挪的时候甲看着，乙看着，丙看着。"
         "丁把胶带从文件柜里拿出来，放进了收纳盒里，挪的时候甲看着，乙在门外，丙看着。")
    g = certify_hard(G, ["甲", "乙", "丙"], "胶带", ["甲", "乙", "丙", "丁"])
    eq("手算7 s", g["s"], [2, 1, 0]); eq("手算7 r", g["r"], 3); eq("手算7 locs", g["locs"], ["收纳盒", "文件柜", "抽屉"])

    # 编码核对（论文附录 A 同款）：各题集原金标 == 本编码器第 k 层位置。只核金标，不统计 r。
    if real_data:
        n_chk = {"order": 0, "trueorder": 0, "hard": 0}
        for l in open(BUILD / "order" / "items.jsonl"):
            it = json.loads(l)
            if it["qkind"] != "main":
                continue
            ch = it["question"].replace("现在在哪里？", "").split("以为")[:-1]
            res = certify_order(it["story"], ch)
            n_chk["order"] += 1
            if res["gold"] != it["options"][it["gold_idx"]]:
                bad.append(f"编码核对 order {it['key']}")
        for p in json.load(open(BUILD / "trueorder" / "val" / "samples.json")):
            for v in "xy":
                res = certify_trueorder(p[v]["story"], p["chain"])
                n_chk["trueorder"] += 1
                if res["gold"] != p[v]["gold"]:
                    bad.append(f"编码核对 trueorder {p['pair_id']}|{v}")
        for l in open(BUILD / "hard" / "items.jsonl"):
            it = json.loads(l)
            if it["axis"] != "h1" or it["qkind"] != "belief":
                continue
            res = certify_hard(it["story"], it["chain"], it["obj"], it["chars"])
            n_chk["hard"] += 1
            if res["gold"] != it["answer"]:
                bad.append(f"编码核对 hard {it['key']}")
        print("编码核对条数", n_chk)
    if bad:
        print("SELFTEST FAIL"); [print(" ", b) for b in bad[:30]]; print(f" 共 {len(bad)} 条")
        return 1
    print("SELFTEST OK")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    print(__doc__)
