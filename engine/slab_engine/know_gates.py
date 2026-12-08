"""exp023 硬门（010 §6.2 的开发集可执行子集）。每个门返回 dict(name, ok, detail)。"""
from __future__ import annotations

import re
from collections import Counter

from . import know_pools as P
from .know_ledger import certificate_ok, provenance_ok, replay_equal, simulate_k, witness_set

PUBLIC_RX = re.compile("当着|当众|大声|扬声|提高嗓门|高喊|高声|喊")

BANNED = ["知道", "不知道", "不清楚", "得知", "听说", "明白", "以为", "误以为", "蒙在鼓里", "心里清楚", "被告知", "晓得", "知情",
          "心里有数", "心知肚明", "一无所知", "恍然大悟", "察觉", "觉察", "意识到", "心里有底", "知晓", "知悉", "获悉", "得悉", "听闻",
          "深信", "认定", "误认", "才弄明白"]
REACTION = ["点头", "皱眉", "一惊", "恍然", "笑了", "没当回事", "没人当真", "没人在意", "笑着说", "愣住", "诧异", "怔住", "会心一笑",
            "若有所思", "脸色一变", "倒吸一口气", "心领神会", "颔首", "置若罔闻", "一笑而过", "吃了一惊", "松了口气", "眼睛一亮"]
MENTAL = ["当真", "在意", "留意", "只顾着", "注意到", "留神", "惦记", "放在心上", "想起", "琢磨", "寻思", "走神", "出神", "留心",
          "上心", "揣测", "听清", "起疑", "信以为真"]
ALLBAD = BANNED + REACTION + MENTAL


def g_ledger(items_b):
    bad = []
    for its, b in items_b:
        for ver in (0, 1):
            ev = b["_events"][ver]
            led = simulate_k(b["chars"], ev)
            info = b["qinfo"][ver] if "qinfo" in b else "I"
            ok1 = replay_equal(b["chars"], ev)
            ok2 = provenance_ok(led, ev)
            ok3, k = certificate_ok(led, b["chars"], ev, info)
            if not (ok1 and ok2 and ok3):
                bad.append((its[0]["id"], ver, ok1, ok2, ok3))
    return dict(name="G-ledger-1/2/3(枚举器=blocks)", ok=not bad, detail=f"违反 {len(bad)}")


def g_witness(items_b):
    """G-ledger-4（v4 改：按「被问的那次获得」回溯来源链，而非全局数见证者）：
    链必须终止于亲见根或编造根；根在选项里（或编造 → 「没有人」）。另报全局见证者数分布。"""
    bad, dist = 0, Counter()
    for its, b in items_b:
        if b["qtype"] != "C":
            continue
        for ver in (0, 1):
            led = simulate_k(b["chars"], b["_events"][ver])
            info = b["qinfo"][ver]
            dist[len(witness_set(led, info))] += 1
            g = [x for x in led.gains if x["who"] == b["T"] and x["info"] == info][0]
            n = 0
            while g["via"] == "told" and not g["fabricated"]:
                prev = [x for x in led.gains if x["who"] == g["src"] and x["info"] == info and x["step_idx"] < g["step_idx"]]
                if not prev:
                    bad += 1
                    break
                g = prev[-1]
                n += 1
            else:
                root_ok = g["fabricated"] or (g["via"] == "witness" and g["who"] in b["opts"])
                bad += 0 if root_ok else 1
    return dict(name="G-ledger-4(来源链终止于亲见根/编造根)", ok=bad == 0, detail=f"违反 {bad}；全局见证者数分布 {dict(dist)}")


def g_c_unique(pairs, bs):
    """v7 新门（reviewer 外审 P0-2，coordinating agent 改法）：C 从 T 往上追的转述链路径唯一（链上每个节点往下传之前只有一个来源、T 只获得一次）；
    金 = 链根（亲见者）；编造内容（info, val）不与该信息的任何真实放置重合，编造题金 =「源头没人亲眼见到」；
    且诚实题的两个放置者都确实亲见（witness_set ≥ 2，挡「找放置句取施事」）。"""
    from .know_gen import chain_unique
    bad = []
    for its, b in zip(pairs, bs):
        for ver in (0, 1):
            ev = b["_events"][ver]
            info = b["qinfo"][ver]
            led = simulate_k(b["chars"], ev)
            gold = its[ver]["gold_label"]
            real = [v for _, v in led.truth_hist.get(info, [])]
            fab = [e.val for e in ev if e.kind == "tell" and e.lie and e.info == info]
            if fab:
                ok = gold == NONE_C_ and not any(v in real for v in fab)
            else:
                g = [x for x in led.gains if x["who"] == b["T"] and x["info"] == info][0]
                while g["via"] == "told":
                    g = [x for x in led.gains if x["who"] == g["src"] and x["info"] == info and x["step_idx"] < g["step_idx"]][-1]
                ok = chain_unique(led, info, b["T"], ev) and g["who"] == gold and gold in witness_set(led, info) \
                    and len(witness_set(led, info)) >= 2
            if not ok:
                bad.append((its[ver]["id"], gold))
    return dict(name="G-C-unique(链路径唯一·金=链根·编造≠真实放置)", ok=not bad, detail=f"违反 {len(bad)} {bad[:2]}")


NONE_C_ = "源头没人亲眼见到"


def g_filler(pairs, bs, typ):
    """v7 新门（reviewer 外审 P0-1 / P2）：A 的流言（filler，非环境句）不得写出该话题在故事里出现过的任何取值（真值）；
    D 的「旧条子」流言不得写出金值。"""
    bad = []
    for its, b in zip(pairs, bs):
        for ver in (0, 1):
            ev = b["_events"][ver]
            fills = [e.text for e in ev if e.kind == "filler" and e.tag == "distractor" and e.text not in P.AMBIENT]
            if typ in ("A", "B", "AM"):  # v8：AM 同 A（外审 r1 P2-4）
                vals = {e.val for e in ev if e.info == "I" and e.val}
                if any(v in t for t in fills for v in vals):
                    bad.append(its[ver]["id"])
            else:
                g = its[ver]["gold_label"]
                if any(g in t for t in fills):
                    bad.append(its[ver]["id"])
    what = {"A": "A 流言写出真值", "B": "B 流言/旧通知写出宣布值", "AM": "AM 流言写出真值", "DM": "DM 任一流言写出金值"}.get(typ, "D 任一流言写出金值")
    return dict(name=f"G-filler({what})", ok=not bad, detail=f"违反 {len(bad)} {bad[:2]}")


def g_b_public(pairs, bs):
    """v7 新门（reviewer 外审 P0-3）：账本按「同屋都听见」算，所以任何 tell 句都不得是私下读法——B 的每条 tell 句必须含公开词。"""
    bad = 0
    for its, b in zip(pairs, bs):
        for it in its:
            for s, k in zip(it["sents"], it["skinds"]):
                if k == "tell" and not PUBLIC_RX.search(s):
                    bad += 1
    return dict(name="G-B-public(tell 句公开式)", ok=bad == 0, detail=f"违反 {bad}")


def s1_positions(items):
    pos = Counter(it["gold"] for it in items)
    n = len(items)
    marg = {i: round(pos[i] / n, 3) for i in range(4)}
    pairs = {}
    for k in range(0, n, 2):
        pairs[(items[k]["gold"], items[k + 1]["gold"])] = pairs.get((items[k]["gold"], items[k + 1]["gold"]), 0) + 1
    mx = max(pairs.values()) / (n / 2)
    return dict(name="S1 金位置配平", ok=max(marg.values()) <= .35, detail=f"边际 {marg}；联合最大格 {mx:.3f}；联合格数 {len(pairs)}/16")


def s3_words(items):
    hits = Counter()
    for it in items:
        for w in ALLBAD:
            if w in it["story"]:
                hits[w] += 1
    return dict(name="S3 禁用/反应/心理词", ok=not hits, detail=f"命中 {dict(hits)}")


def s4_names(items):
    bad = 0
    for k in range(0, len(items), 2):
        a, b = items[k], items[k + 1]
        ca = Counter(re.findall("|".join(map(re.escape, a["chars"])), a["story"]))
        cb = Counter(re.findall("|".join(map(re.escape, b["chars"])), b["story"]))
        if ca != cb:
            bad += 1
    return dict(name="S4 名字多重集两版一致", ok=bad == 0, detail=f"不一致 {bad} 对")


def s10_gold_share(items, typ):
    c = Counter(it["gold_label"] if typ in ("C", "E") or "没听" in it["gold_label"] else "val" for it in items)
    n = len(items)
    if typ == "A":
        sh = c["没听到过这回事"] / n
        ok = .2 <= sh <= .35
        d = f"「没听到」占 {sh:.3f}（要求 [.2,.35]）"
    elif typ == "C":
        sh = c[P_NONE_C] / n
        ok = .15 <= sh <= .35
        d = f"「没有人」占 {sh:.3f}（要求 [.15,.35]）"
    elif typ == "E":
        sh = c["都没有穿帮"] / n
        ok = .15 <= sh <= .35
        d = f"「都没有穿帮」占 {sh:.3f}（要求 [.15,.35]）"
    else:
        sh = 0
        ok = True
        d = "—"
    return dict(name="S10 金类占比", ok=ok, detail=d)


P_NONE_C = "源头没人亲眼见到"


def s12_frames(items, split="dev"):
    toks = set(P.NAMES[split]) | {w for _, rs in P.SCENES[split] for r in rs for w in P.ROOM_SURF[r]} | set(P.OBJECTS[split])
    toks |= {x for _, vs in P.FACTS[split] for x in vs} | {t for t, _ in P.FACTS[split]}
    toks |= {c for g in P.CONTAINERS[split] for c in g}
    rx = re.compile("|".join(map(re.escape, sorted(toks, key=len, reverse=True))) + r"|\d\d:\d\d")
    fr = Counter(rx.sub("□", it["story"]) for it in items)
    mx = max(fr.values()) / len(items)
    return dict(name="S12 整题框架复现", ok=mx <= .1, detail=f"不同框架 {len(fr)}/{len(items)}；最大簇占 {mx:.3f}")


def s_diff(items):
    ds = []
    for k in range(0, len(items), 2):
        a, b = items[k]["sents"], items[k + 1]["sents"]
        ds.append(sum(1 for x, y in zip(a, b) if x != y))
    return dict(name="S5' 两版差异句数", ok=max(ds) <= 5, detail=f"均值 {sum(ds)/len(ds):.2f}，最大 {max(ds)}，直方 {dict(sorted(Counter(ds).items()))}")


def g_alias(pairs, bs):
    """v5 G-alias：每句渲染文本里的房间表面词 ↔ 账本事件房间一致。
    句内出现的房间表面词集合，须恰为该句所属事件房间的集合（场所名不是房间，不计）；两版同句取词序号相同。"""
    bad = 0
    allw = sorted(P.ROOM_OF, key=len, reverse=True)
    for its, b in zip(pairs, bs):
        for ver in (0, 1):
            it, ev = its[ver], b["_events"][ver]
            for s, ow in zip(it["sents"], it["owner"]):
                want = {ev[i].room for i in ow if ev[i].room}
                got, rest = set(), s
                for w in allw:
                    if w in rest:
                        got.add(P.ROOM_OF[w])
                        rest = rest.replace(w, "□")
                if want and got != want:
                    bad += 1
        if len(its[0]["sents"]) == len(its[1]["sents"]):
            pass
    return dict(name="G-alias(渲染房间词↔账本房间)", ok=bad == 0, detail=f"违反 {bad}")


def g_d_reality(pairs, bs):
    """v5 新门（外审 P1-1，010 §三 D 行 / S8）：D 的「金 = 现实（最终真值）」占比 ≤ .35；另报金落在初值 / 中间值 / 终值的分布。"""
    n = c = 0
    dist = Counter()
    for its, b in zip(pairs, bs):
        for ver in (0, 1):
            led = simulate_k(b["chars"], b["_events"][ver])
            vals = [v for _, v in led.truth_hist["I"]]
            gold = its[ver]["gold_label"]
            n += 1
            c += gold == led.truth["I"]
            dist["初值" if gold == vals[0] else "终值" if gold == vals[-1] else "中间值"] += 1
    return dict(name="S8-D 金=现实占比", ok=c / n <= .35, detail=f"{c / n:.3f}（要求 ≤ .35）；金落点 {dict(dist)}")


def s16_pools():
    ok = True
    for pool in (P.NAMES, P.OBJECTS):
        a, b, c = map(set, (pool["dev"], pool["val"], pool["sealed"]))
        ok &= not (a & b or a & c or b & c)
    rm = [set(w for _, rs in P.SCENES[k] for r in rs for w in P.ROOM_SURF[r]) for k in ("dev", "val", "sealed")]
    ok &= not (rm[0] & rm[1] or rm[0] & rm[2] or rm[1] & rm[2])
    tp = [set(t for t, _ in P.FACTS[k]) for k in ("dev", "val", "sealed")]
    ok &= not (tp[0] & tp[1] or tp[0] & tp[2] or tp[1] & tp[2])
    return dict(name="S16 池互斥(人名/房间/话题/物品)", ok=ok, detail="")


def run_gates(typ, pairs, bs, split="dev"):
    items = [it for pr in pairs for it in pr]
    res = [g_ledger(list(zip(pairs, bs))), g_alias(pairs, bs), g_witness(list(zip(pairs, bs))), s1_positions(items), s3_words(items),
           s4_names(items), s10_gold_share(items, typ), s12_frames(items, split), s_diff(items)]
    if typ == "D":
        res.append(g_d_reality(pairs, bs))
    if typ in ("A", "B", "D", "AM", "DM"):
        res.append(g_filler(pairs, bs, typ))
    if typ == "C":
        res.append(g_c_unique(pairs, bs))
    if typ == "B":
        res.append(g_b_public(pairs, bs))
    if typ in ("AM", "DM"):  # v8：二阶两格
        res.append(g_order(pairs, bs))
    if typ == "DM":
        res.append(g_d_reality(pairs, bs))
    res.append(s2_s7(pairs, bs, typ))  # v8：S2/S7 分布门（只加）
    return res


# ───────────── v8 新门（010 §0.10）─────────────

def _first_mentioned(it):
    """选项里在正文最先出现的那个（都没出现 → None）。"""
    pos = [(it["story"].find(o), o) for o in it["options"] if it["story"].find(o) >= 0]
    return min(pos)[1] if pos else None


def s2_s7(pairs, bs, typ):
    """v8：把 §6.2 的 S2 / S7 分布硬门接进 run_gates（reviewer 遗留 P1-4）。
    C：S2「金 = 正文首提人名」∈ [.2,.4]；S7「金 = 被问信息最早告知说者」∈ [.2,.4]；「金 = 最后告知说者」∈ [.2,.4]
       对 C1/C2 **不适用（结构性，§0.9-1）**——只报不判（C0 照判）。
    DM：S2「金 = 首提容器」≤ .4；S7「金 = 被问物品最后一条事件句的值」≤ .4（上界，金只落两类槽，不设下界）。
    AM：选项不是正文字面值，「首提」结构上恒为 0；S7 无说者 / 值槽，标不适用。
    其余型（A/B/D/E）：§6.2 只对 C 设硬门，这里只报不判（不让 run7 / val 因新门重抽）。"""
    items = [it for pr in pairs for it in pr]
    n = len(items)
    fm = sum(_first_mentioned(it) == it["gold_label"] for it in items) / n
    if typ == "C":
        early = late = 0
        for its, b in zip(pairs, bs):
            for ver in (0, 1):
                tl = [e.actor for e in b["_events"][ver] if e.kind == "tell" and e.info == b["qinfo"][ver]]
                g = its[ver]["gold_label"]
                early += bool(tl) and tl[0] == g
                late += bool(tl) and tl[-1] == g
        early, late = early / n, late / n
        tier = its[0]["tier"]
        late_na = tier in (1, 2)
        ok = .2 <= fm <= .4 and .2 <= early <= .4 and (late_na or .2 <= late <= .4)
        if tier == 0:  # C0 role=dropped（v7 起不计入任何表），只报不判
            return dict(name="S2/S7 C 型分布门(C0 已弃·只报)", ok=True,
                        detail=f"首提 {fm:.3f}；最早告知说者 {early:.3f}；最后告知说者 {late:.3f}；本应判{'过' if ok else '不过'}")
        d = (f"首提 {fm:.3f}；最早告知说者 {early:.3f}；最后告知说者 {late:.3f}"
             + ("（不适用：结构性，§0.9-1）" if late_na else "") + "；要求各 ∈ [.2,.4]")
        return dict(name="S2/S7 C 型分布门", ok=ok, detail=d)
    if typ == "DM":
        last = 0
        for its, b in zip(pairs, bs):
            for ver in (0, 1):
                vs = [e.val for e in b["_events"][ver] if e.kind in ("reveal", "change", "tell") and e.info == "I" and e.val]
                last += bool(vs) and vs[-1] == its[ver]["gold_label"]
        last /= n
        return dict(name="S2/S7 DM 分布门", ok=fm <= .4 and last <= .4,
                    detail=f"金=首提容器 {fm:.3f}；金=最后事件值 {last:.3f}（要求各 ≤ .4）")
    if typ == "AM":
        return dict(name="S2/S7 AM 分布门", ok=fm <= .4, detail=f"金=首提选项 {fm:.3f}（选项非正文字面，结构上 0）；S7 不适用（无说者/值槽）")
    return dict(name=f"S2/S7(只报·{typ} 非硬门)", ok=True, detail=f"金=首提选项 {fm:.3f}")


def g_order(pairs, bs):
    """v8 有效阶认证（硬门，Q24）：二阶格里「二阶金 ≠ 一阶金（Y 自己的信念）」的题占比 ∈ [.4,.6]；
    每对至少一版二阶金 ≠ 一阶金；每对两版 Y 自己的一阶答案相同（翻转只动 X 是否亲见 Y 的获得）。"""
    n = diff = nodiff_pair = fo_var = 0
    for its in pairs:
        d = [it["gold_label"] != it["proxy"]["fo"] for it in its]
        n += 2
        diff += sum(d)
        nodiff_pair += not any(d)
        fo_var += its[0]["proxy"]["fo"] != its[1]["proxy"]["fo"]
    r = diff / n
    ok = .4 <= r <= .6 and nodiff_pair == 0 and fo_var == 0
    return dict(name="G-order(二阶金≠一阶金占比∈[.4,.6]·每对≥1版·两版一阶同)", ok=ok,
                detail=f"占比 {r:.3f}；无差异对 {nodiff_pair}；两版一阶不同对 {fo_var}")
