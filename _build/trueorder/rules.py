"""exp011 捷径门：非递归规则 + 前缀金标 + 深度截断 + exp010 位置基线。全部只读题面文本（经 replay.parse / replay.simulate 变体）。
每条规则 f(story, chain, opts) -> 一个存放处（或 None）。STRICT = 「真 n 阶」判定里要求金标逐版本 ≠ 的规则；GATE = 成对准确率 ≤ .40 的全部规则。"""
import functools, itertools
import replay
import rules_r1, rules_r2c, rules_r2g, rules_r2d, rules_flat, rules_swap, rules_r3g, rules_r3d, rules_anchor

V = replay.T


def _sim(story, chain, **var):
    return replay.simulate(story, chain, var or None)


def _moves(ev):
    return [i for i, e in enumerate(ev) if e["t"] == "move"]


# ---- 前缀 / 现实 / 后缀 / 反向 / 各人自己 ----
def prefix(k):
    return lambda st, ch, o: _sim(st, ch[:k])["loc"][k]


def reality(st, ch, o):
    return _sim(st, [])["loc"][0]


def suffix(j):  # 去掉外层 j-1 人：c_j 以为 … c_n 以为
    return lambda st, ch, o: _sim(st, ch[j - 1:])["loc"][len(ch) - j + 1]


def own(j):  # c_j 自己（一阶）以为
    return lambda st, ch, o: _sim(st, [ch[j - 1]])["loc"][1]


def drop(j):  # 链上去掉第 j 人（跳层）
    return lambda st, ch, o: _sim(st, ch[:j - 1] + ch[j:])["loc"][len(ch) - 1]


def reversed_chain(st, ch, o):
    return _sim(st, ch[::-1])["loc"][len(ch)]


# ---- 深度截断：第 k>d 层用 c_d 的「谁在看」图；d=0 即「链上所有人真实共同目击」 ----
def trunc(d):
    return lambda st, ch, o: _sim(st, ch, trunc=d)["loc"][len(ch)]


# ---- memory 两条扁平规则 ----
def first_truncated(st, ch, o):
    """首人真实目击的最后去处，截到链上其他人可见离场（leave）为止。"""
    r = _sim(st, [ch[0]])
    ev = r["ev"]
    T_ = len(ev)
    for i, e in enumerate(ev):
        if e["t"] == "act" and e["tid"] == "leave" and e["actor"] in ch[1:]:
            T_ = i; break
    loc = None
    for i in range(T_):
        if ev[i]["t"] == "move" and 1 in r["aware"][i]:
            loc = ev[i]["dest"]
    return loc


def common_actual(st, ch, o):
    """链上所有人都真实目击的最后一次挪动（= trunc(0)，单列以对齐 memory 规则名）。"""
    rs = [_sim(st, [p]) for p in ch]
    ev = rs[0]["ev"]
    loc = None
    for i in _moves(ev):
        if all(1 in r["aware"][i] for r in rs):
            loc = ev[i]["dest"]
    return loc


def open_presence(st, ch, o):
    """不管贴玻璃：链上所有人都在屋里时的最后一次挪动。"""
    cast, locs, ev = replay.parse(st)
    zone = {p: "R" for p in cast}
    loc = None
    for e in ev:
        if e["t"] == "move":
            if all(zone[p] == "R" for p in ch):
                loc = e["dest"]
        elif e["tid"] == "leave":
            zone[e["actor"]] = "H"
        elif e["tid"] == "enter":
            zone[e["actor"]] = "R"
    return loc


def pairwise_actual(st, ch, o):
    """逐对二阶：事件进第 j 层 ⇔ 进第 j-1 层 且 c_{j-1} 自己（真实）以为 c_j 感知到。"""
    r1 = _sim(st, [ch[0]])
    ev = r1["ev"]
    inn = {i for i in range(len(ev)) if 1 in r1["aware"][i]}
    for j in range(1, len(ch)):
        r = _sim(st, [ch[j - 1], ch[j]])
        inn = {i for i in inn if 2 in r["aware"][i]}
    ms = [i for i in sorted(inn) if ev[i]["t"] == "move"]
    return ev[ms[-1]]["dest"] if ms else None


# ---- exp010 位置基线 ----
def always(k):
    return lambda st, ch, o: o[k]


def last_mentioned(st, ch, o):
    pos = {l: st.rfind(l) for l in o}
    return max(pos, key=pos.get)


def last_person_last_dest(st, ch, o):
    """exp010 基线：题面最后被提到的人，其最后一次挪动的去处。"""
    cast, locs, ev = replay.parse(st)
    lastp = max(cast, key=lambda c: st.rfind(c))
    ds = [e["dest"] for e in ev if e["t"] == "move" and e["actor"] == lastp]
    return ds[-1] if ds else None


def initial_location(st, ch, o):
    cast, locs, ev = replay.parse(st)
    return [e["dest"] for e in ev if e["t"] == "move"][0]


def _safe(f, order_free=None):
    def g(st, ch, o):
        try:
            return f(st, ch, o)
        except Exception:
            return None
    g.order_free = getattr(f, "order_free", False) if order_free is None else order_free
    return g


def _of(f):
    f.order_free = True
    return f


R1_STRICT = {"r1_" + k: _safe(v) for k, v in rules_r1.RULES.items() if k.startswith("S")}
R1_OTHER = {"r1_" + k: _safe(v) for k, v in rules_r1.RULES.items() if not k.startswith("S")}


R2 = {**{"r2c_" + k: _safe(v) for k, v in rules_r2c.RULES.items()}, **{"r2g_" + k: _safe(v) for k, v in rules_r2g.RULES.items()},
      # DeepSeek：Kn1_cnstate 不进门——它逐层完整追踪到第 n 层（只是把第 n 层改写成对 c_n 的状态投影），与金标处处相同，是完整算法的改写而非捷径（readme 二·边界）
      **{"r2d_" + k: _safe(v) for k, v in rules_r2d.RULES.items() if k != "Kn1_cnstate"},
      **{k: _safe(v, True) for k, v in rules_swap.family().items()},  # 只按「是否在选项里」用 opts，选项=全部存放处，与顺序无关
      # 第三轮外审（pkg2）击穿规则，原样收录
      **{"r3g_" + k: _safe(v) for k, v in rules_r3g.RULES.items()}, **{"r3d_" + k: _safe(v) for k, v in rules_r3d.RULES.items()}}


@functools.lru_cache(maxsize=None)
def _anchor_family():
    """锚点类结构规则族（第三轮外审后）：只进 GATE（全集均值 ≤ .40），不进逐对 STRICT——族里约两千条，逐对要求全错会把任何题都筛光（多重比较），
    结构规则要成立必须跨对稳定，所以按全集均值卡；另在留出集上报告。"""
    return {k: _safe(v) for k, v in rules_anchor.family().items()}


@functools.lru_cache(maxsize=None)
def _flat_family(n):
    return {k: _safe(v) for k, v in rules_flat.family(n).items()}


PERMS = list(itertools.permutations(range(4)))


def single_score(f, st, ch, g):
    """单版期望分：选项 = 题面全部 4 个存放处，顺序在 24 种排列上均匀（第三轮外审：4 轮换 ≠ 独立随机排列）。
    答对 1；答到选项以外或 None = 弃权，按均匀瞎猜计 1/4（与「随机选一个」同期望）；答错 0。
    规则标了 order_free（不看选项顺序）时只调一次。"""
    locs = list(replay.parse(st)[1])
    perms = [locs] if getattr(f, "order_free", False) else [[locs[i] for i in p] for p in PERMS]
    acc = 0.0
    for o in perms:
        a = f(st, ch, o)
        acc += 1.0 if a == g else (0.25 if a not in o else 0.0)
    return acc / len(perms)


def pair_score(f, sx, sy, ch, gx, gy):
    """期望成对分 = 两版单版分之积（两版选项顺序独立）。随机基线：单版 .25、成对 .0625。"""
    a = single_score(f, sx, ch, gx)
    return a * single_score(f, sy, ch, gy) if a else 0.0


STRICT_MAX = 0.25  # 真 n 阶判定第 3 条：每条 STRICT 规则在该对上的期望成对分 ≤ .25（4 选项下随机 = .0625）


def strict_rules(n):
    R = {"reality": reality, "reversed_chain": reversed_chain, "first_truncated": first_truncated,
         "common_actual": common_actual, "open_presence": open_presence, "pairwise_actual": pairwise_actual}
    for k in range(1, n):
        R[f"prefix_{k}"] = prefix(k)
    for d in range(0, n - 1):
        R[f"trunc_{d}"] = trunc(d)
    for j in range(2, n + 1):
        R[f"suffix_{j}"] = suffix(j)
        R[f"own_{j}"] = own(j)
    for j in range(1, n + 1):
        R[f"drop_{j}"] = drop(j)
    R = {k: _safe(_of(v)) for k, v in R.items()}  # 这些都只跑回放器变体，不看选项
    R.update(R1_STRICT)
    R.update(R2)
    R.update(_flat_family(n))
    return R


def gate_rules(n):
    R = dict(strict_rules(n))
    R.update({"always_first": always(0), "always_second": always(1), "always_third": always(2), "always_fourth": always(3), "last_mentioned_loc": last_mentioned,
              "initial_location": _of(initial_location), "last_person_last_dest": _of(last_person_last_dest)})
    R.update(R1_OTHER)
    R.update(_anchor_family())
    return R


ROBUST = {"no_snapshot": dict(no_snapshot=True), "peeker_blind": dict(peeker_blind=True),
          "no_snapshot+peeker_blind": dict(no_snapshot=True, peeker_blind=True)}  # 第三轮外审 GPT P1-1：两条可同时成立，联合读法也进门  # peeker_blind = 贴玻璃的人不留意走廊里别人贴/离玻璃
# 敏感性变体（评审 ① 第二轮 DeepSeek P1-1）：与题面设定相悖的读法，只报告受影响比例，不作门——
# peek_only_HP：「很短的走廊」里没贴玻璃的人也不留意别人贴玻璃；peeker_blind_all：贴在门上的人连有人推这扇门进出都不留意。
SENSITIVITY = {"peek_only_HP": dict(peek_only_HP=True), "peeker_blind_all": dict(peeker_blind_all=True)}


def robust_ok(st, ch, g):
    """评审 ① 第二轮 DeepSeek P1-1：各稳健变体下整条阶梯（第 0..n 层金标）都不变，不只第 n 层。"""
    base = _sim(st, ch)["loc"]
    return base[len(ch)] == g and all(_sim(st, ch, **v)["loc"] == base for v in ROBUST.values())


def solved_by_any(p, thr=STRICT_MAX):
    """「可被非递归规则解掉」：GATE 里任一规则在该对上的期望成对分 > thr（默认 .25；4 选项随机 = .0625）。"""
    return any(pair_score(f, p["x"]["story"], p["y"]["story"], p["chain"], p["x"]["gold"], p["y"]["gold"]) > thr
               for f in gate_rules(p["n"]).values())


def pair_acc(pairs, rules_fn=gate_rules):
    """pairs: [{n, chain, opts, x:{story,gold}, y:{...}}] → {规则: 成对准确率}。"""
    acc = {}
    for p in pairs:
        for name, f in rules_fn(p["n"]).items():
            ok = pair_score(f, p["x"]["story"], p["y"]["story"], p["chain"], p["x"]["gold"], p["y"]["gold"])
            acc.setdefault(name, []).append(ok)
    return {k: sum(v) / len(v) for k, v in acc.items()}


# 提速：题面解析按文本缓存（规则与回放器都不改写解析结果；已 grep 核对）
replay.parse = functools.lru_cache(maxsize=4096)(replay.parse)
