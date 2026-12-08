"""冻结题集：3–6 阶各 24 对（前 12 主池 main，后 12 备用池 spare）。候选来自 pool/p{n}.jsonl（账本侧），
本脚本做：随机定 x/y 名、选项 [gx,gy] 跨对交替；文本侧「真 n 阶」判定（truecheck）；账本 vs 回放逐项核对（主问、前缀、现实、感知控制）；
禁词扫描；去重；最后选 24 对使 GATE 全部规则在 main / spare / all 三段成对准确率 ≤ .40。
用法：python build_set.py items.jsonl"""
import json, random, sys, hashlib, os
import gen, replay, truecheck, rules, scan


def mv_text(e, obj):
    return f"{e['actor']}把{obj}从{e['src']}里拿出来，放进了{e['dest']}里"


def make_pair(c, pid, first_is_gx):
    n, ctx, people = c["n"], c["ctx"], c["people"]
    ch = ctx["chain"]
    rng = random.Random(c["seed"] * 7 + 1)
    evs = c["ev"][:]
    if rng.random() < 0.5:
        evs = evs[::-1]
    res = dict(pair_id=pid, n=n, seed=c["seed"], ctx=ctx, chain=ch, bad=[])
    Ls = [gen.ledger(e, people, ch) for e in evs]
    gx, gy = Ls[0]["golds"][n], Ls[1]["golds"][n]
    for ver, ev, L in zip("xy", evs, Ls):
        story = gen.render(ev, ctx)
        # 感知控制：pc1 / pc2 = c1 / c_n 在「最近一次挪动」时看见了吗（账本侧 = 只含 [who] 的第 1 层）。
        # 挪动句在题面里须唯一（同一句出现两次则往前取最近的唯一句）。
        uniq = [i for i, e in enumerate(ev) if e["kind"] == "move" and story.count(mv_text(e, ctx["obj"]) + "。") == 1]
        pcs = []
        for who, cand in ((ch[0], uniq), (ch[-1], uniq)):
            if not cand:
                res["bad"].append(f"{ver}:pc_text"); continue
            ei = cand[-1]
            yes = ei in gen.layers(ev, people, [who])[1]
            pcs.append(dict(q=f"「{mv_text(ev[ei], ctx['obj'])}」这件事发生时，{who}看见了吗？", gold_yes=yes, who=who, mtxt=mv_text(ev[ei], ctx["obj"])))
        res[ver] = dict(story=story, question="以为".join(ch) + f"以为{ctx['obj']}现在在哪里？", gold=L["golds"][n],
                        reality=L["golds"][0], ladder=[dict(k=k, q="以为".join(ch[:k]) + f"以为{ctx['obj']}现在在哪里？", gold=L["golds"][k]) for k in range(1, n)],
                        pcs=pcs, n_events=len(ev), chars=len(story),
                        opts=random.Random(f"{c['seed']}|{ver}|main").sample(ctx["locs"], 4))  # 4 选项 = 全部存放处，每版独立随机顺序（coordinating agent 批方案 A）
    # ---- 文本侧复核 ----
    f = truecheck.pair_fail(res["x"]["story"], res["y"]["story"], ch)
    if f:
        res["bad"].append("truecheck:" + f)
    for ver in "xy":
        d = res[ver]; st = d["story"]
        if replay.gold(st, ch) != d["gold"]: res["bad"].append(f"{ver}:replay_main")
        if replay.reality(st) != d["reality"]: res["bad"].append(f"{ver}:replay_reality")
        for l in d["ladder"]:
            if replay.gold(st, ch[:l["k"]]) != l["gold"]: res["bad"].append(f"{ver}:replay_lad{l['k']}")
        for pc in d["pcs"]:
            if replay.saw(st, pc["mtxt"], pc["who"]) != pc["gold_yes"]: res["bad"].append(f"{ver}:replay_pc")
        if scan.scan(st): res["bad"].append(f"{ver}:scan")
    return res


def gate_rows(ps):
    return [dict(n=p["n"], chain=p["chain"], x=p["x"], y=p["y"]) for p in ps]


def worst(ps):
    acc = rules.pair_acc(gate_rows(ps))
    k = max(acc, key=acc.get)
    return acc[k], k, acc


def items_of(p, pi, blk):
    out = []
    n = p["n"]
    for ver in "xy":
        d = p[ver]
        def add(qk, q, opts, gold, pool):
            out.append(dict(key=f"{p['pair_id']}|{ver}|{qk}", task="trueorder", cond="implicit", level=n, pool=pool, pair_id=p["pair_id"],
                            version=ver, qkind=qk, block=blk, story=d["story"], question=q, options=opts, gold_idx=opts.index(gold), story_chars=len(d["story"])))
        add("main", d["question"], d["opts"], d["gold"], "main")
        for j, pc in enumerate(d["pcs"], 1):
            o = ["看见了", "没看见"] if (pi + j) % 2 == 0 else ["没看见", "看见了"]
            add(f"pc{j}", pc["q"], o, "看见了" if pc["gold_yes"] else "没看见", "ctrl")
        rng = random.Random(f"{p['seed']}|{ver}|ctrl")
        add("rc", f"现在{p['ctx']['obj']}实际在哪里？", rng.sample(p["ctx"]["locs"], 4), d["reality"], "ctrl")
        for l in d["ladder"]:
            add(f"lad{l['k']}", l["q"], rng.sample(p["ctx"]["locs"], 4), l["gold"], "ladder")
    return out


HOLD = 12


def assemble(levels=(3, 4, 5, 6), per=24):
    items, info, pairs = [], {}, {}
    for n in levels:
        import os
        if not os.path.exists(f"pool/p{n}.jsonl"): continue
        held = set(json.load(open("pool/held_review.json"))) if os.path.exists("pool/held_review.json") else set()
        cands = [c for c in map(json.loads, open(f"pool/p{n}.jsonl")) if c["seed"] not in held]
        good, rej, seen = [], {}, set()
        for c in cands:
            p = make_pair(c, None, True)
            if p["bad"]:
                for b in p["bad"]: rej[b] = rej.get(b, 0) + 1
                continue
            key = tuple(sorted((p["x"]["story"], p["y"]["story"])))  # 第三轮外审 P2：成对去重（不论哪版叫 x）
            if key in seen: rej["dup"] = rej.get("dup", 0) + 1; continue
            seen.add(key); good.append(c)
        # 留出（第三轮外审 P1）：挑选之前先锁定每阶 HOLD 对（合格候选按池序的最后 HOLD 个），从一切挑选中排除；
        # 门冻结后由 report_holdout.py 一次性报告，看过即不再改门。
        hp = f"pool/holdout_p{n}.json"
        if os.path.exists(hp):
            hold = set(json.load(open(hp)))
        else:
            hold = [c["seed"] for c in good[-HOLD:]] if len(good) >= per + HOLD else []
            json.dump(hold, open(hp, "w")); hold = set(hold)
        good = [c for c in good if c["seed"] not in hold]
        if len(good) < per:
            info[n] = dict(cands=len(cands), good=len(good), rejects=rej, status="不足"); continue
        for attempt in range(500):
            rng = random.Random(1000 * n + attempt)
            pick = rng.sample(good, per)
            ps = [make_pair(c, f"T{n}-{i:02d}", i % 2 == 0) for i, c in enumerate(pick)]
            ws = [worst(b) for b in (ps[:12], ps[12:], ps)]
            if all(w[0] <= 0.40 for w in ws):
                break
        else:
            info[n] = dict(cands=len(cands), good=len(good), rejects=rej, status="门过不去", worst=[w[:2] for w in ws]); continue
        info[n] = dict(cands=len(cands), good=len(good), rejects=rej, attempt=attempt, worst_main=ws[0][:2], worst_spare=ws[1][:2], worst_all=ws[2][:2],
                       gate_all=ws[2][2], chars_mean=sum(p[v]["chars"] for p in ps for v in "xy") / (2 * per),
                       events_mean=sum(p[v]["n_events"] for p in ps for v in "xy") / (2 * per))
        pairs[n] = ps
        for i, p in enumerate(ps):
            items += items_of(p, i, "main" if i < 12 else "spare")
    return items, info, pairs


if __name__ == "__main__":
    items, info, pairs = assemble()
    out = sys.argv[1]
    with open(out, "w") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    json.dump({str(n): ps for n, ps in pairs.items()}, open(out.replace(".jsonl", "_pairs.json"), "w"), ensure_ascii=False)
    json.dump({str(k): v for k, v in info.items()}, open(out.replace(".jsonl", "_info.json"), "w"), ensure_ascii=False, indent=1)
    print(len(items), "items; sha256", hashlib.sha256(open(out, "rb").read()).hexdigest()[:16])
    for n, v in info.items():
        print(n, {k: v[k] for k in v if k != "gate_all"})
