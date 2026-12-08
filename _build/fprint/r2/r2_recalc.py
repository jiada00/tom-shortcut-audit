"""exp021 评审② 复算（只读 _build/fprint 的题集与 logit 输出，不调模型）。"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, sys, math
from collections import defaultdict
import numpy as np
FP = _os.path.join(_TA_ROOT, "_build/fprint")
sys.path.insert(0, FP)
import classify as C

items = {}
for l in open(f"{FP}/set/diag.jsonl"):
    it = json.loads(l); items[it["uid"]] = it
meta = json.load(open(f"{FP}/set/strategies.json"))
RES = json.load(open(f"{FP}/results.json"))
CONDS = ["q3-8b", "q35-4b", "q35-9b", "q35-4b-base", "q35-9b-base"]
out = {}
for c in CONDS:
    by = defaultdict(dict)
    for l in open(f"{FP}/out/{c}_logit.jsonl"):
        r = json.loads(l); by[r["base"]][r["pres"]] = r
    out[c] = by
rng = np.random.default_rng(0)

def boot(vals, n=2000):
    v = np.array(vals, float)
    if len(v) == 0: return (float("nan"),)*3
    b = v[rng.integers(0, len(v), (n, len(v)))].mean(1)
    return v.mean(), np.percentile(b, 2.5), np.percentile(b, 97.5)

def support(it, s):
    d = it["pred"].get(s)
    return {o for o, p in (d or {}).items() if p > 0}

print("## A 题集结构：正解是否被表内（非 TRUE、非位置）内容策略覆盖")
print("格 | N | 均 1/K | 正解被≥1 条表内内容捷径预测的题比例 | 干净题数（无任何内容捷径给正解） | 仅 TRUE 给的选项数均值")
clean = {}
for key in sorted(meta):
    S = meta[key]["strategies"]
    its = [it for it in items.values() if it["key"] == key]
    cov, cl = [], []
    for it in its:
        g = it["gold"]
        sup = [s for s in S if s != "TRUE" and not C.is_pos(s) and g in support(it, s)]
        cov.append(bool(sup))
        if not sup: cl.append(it["uid"])
    clean[key] = set(cl)
    print(f"{key} | {len(its)} | {np.mean([1/len(i['options']) for i in its]):.3f} | {np.mean(cov):.2f} | {len(cl)}")

def content_scores(it, by_pres):
    """→ (K,) 每个内容在三次呈现里的居中 logit 均值；以及可用呈现数。"""
    K = len(it["options"]); acc = np.zeros(K); n = 0
    for tag, order in C.presentations(it):
        r = by_pres.get(tag)
        if r is None: continue
        sc = np.array(r["scores"]); sc = sc - sc.mean()
        for j, o in enumerate(order): acc[o] += sc[j]
        n += 1
    return acc / max(n, 1), n

print("\n## B 与分类器无关的检验：正解在 K 个选项里的排名（三次呈现居中 logit 平均，消掉位置偏好）")
print("rank_pct = (比正解低的选项数)/(K−1)，随机 = .50。clean_vs = 正解胜过『没有任何表内策略支持的选项』的比例（随机 .50）。")
print("条件 | 格 | 全部题 rank_pct [95%CI] | 干净冲突题 rank_pct (n) | 正解 vs 无支持干扰项 胜率 (n题)")
B = {}
for c in CONDS:
    for key in sorted(meta):
        S = meta[key]["strategies"]
        its = [it for it in items.values() if it["key"] == key]
        rp_all, rp_cl, win = [], [], []
        for it in its:
            sc, n = content_scores(it, out[c][it["uid"]])
            if n < 3: continue
            K = len(it["options"]); g = it["options"].index(it["gold"])
            rp = (sc < sc[g]).sum() / (K - 1)
            rp_all.append(rp)
            if it["uid"] in clean[key]: rp_cl.append(rp)
            # 无支持干扰项：没有任何非 TRUE 内容策略给它权重的选项
            sup = set()
            for s in S:
                if s != "TRUE" and not C.is_pos(s): sup |= support(it, s)
            free = [j for j, o in enumerate(it["options"]) if o not in sup and o != it["gold"]]
            if free: win.append(np.mean([sc[g] > sc[j] for j in free]))
        a = boot(rp_all); b = boot(rp_cl); w = boot(win)
        B[(c, key)] = (a, b, len(rp_cl), w, len(win))
        print(f"{c} | {key} | {a[0]:.2f} [{a[1]:.2f}–{a[2]:.2f}] | {b[0]:.2f} ({len(rp_cl)}) | {w[0]:.2f} [{w[1]:.2f}–{w[2]:.2f}] ({len(win)})")

print("\n## B2 按条件 × 题型汇总 rank_pct（题级均值；>.5 = 正解比平均选项更被偏好）")
for c in CONDS:
    row = []
    for dom in ("il", "lb:next", "lb:why", "lk"):
        v = []
        for key in meta:
            if key.startswith(dom):
                its = [it for it in items.values() if it["key"] == key]
                for it in its:
                    sc, n = content_scores(it, out[c][it["uid"]])
                    K = len(it["options"]); g = it["options"].index(it["gold"])
                    v.append((sc < sc[g]).sum() / (K - 1))
        m = boot(v); row.append(f"{dom} {m[0]:.2f} [{m[1]:.2f}–{m[2]:.2f}]")
    print(c, " | ".join(row))

print("\n## C lk：0 层答案与正解重合 → 正确率分解（按呈现计；正确率按 run_model 的 pick，含格式错呈现）")
print("条件 | 格 | 重合率 | 总正确率 | F0=正解题上正确率 | F0≠正解题上正确率（随机 .33） | F0≠正解题上答 F0 的比例 | F0≠正解题上答『既非 F0 也非正解』比例")
for c in CONDS:
    for key in ["lk:k1", "lk:k2", "lk:k3", "lk:k4"]:
        f0 = {"lk:k1": "D·截到k−1", "lk:k2": "D·截到k−2"}.get(key, "F0·只答0层")
        its = [it for it in items.values() if it["key"] == key]
        hit_eq, hit_ne, f0_ne, oth_ne, ov = [], [], [], [], []
        for it in its:
            d = it["pred"].get(f0) or it["pred"].get("F0·只答0层")
            f0opt = max(d, key=d.get)
            eq = f0opt == it["gold"]; ov.append(eq)
            for tag, order in C.presentations(it):
                r = out[c][it["uid"]][tag]
                ans = it["options"][order[r["pick"]]]
                (hit_eq if eq else hit_ne).append(ans == it["gold"])
                if not eq:
                    f0_ne.append(ans == f0opt); oth_ne.append(ans != f0opt and ans != it["gold"])
        tot = np.mean(hit_eq + hit_ne)
        print(f"{c} | {key} | {np.mean(ov):.2f} | {tot:.2f} | {np.mean(hit_eq):.2f} | {np.mean(hit_ne):.2f} | {np.mean(f0_ne):.2f} | {np.mean(oth_ne):.2f}")

print("\n## D 低于随机：题级正确率均值 vs 均 1/K（题整簇自助 95% CI）；另给『表内内容策略均匀混用』答题者的期望正确率")
print("条件 | 格 | 正确率 [CI] | 随机 | CI 上界 < 随机？ | 表内捷径均匀混用期望")
for c in CONDS:
    for key in sorted(meta):
        S = meta[key]["strategies"]
        its = [it for it in items.values() if it["key"] == key]
        acc = [np.mean([out[c][it["uid"]][t]["correct"] for t, _ in C.presentations(it)]) for it in its]
        rnd = np.mean([1/len(it["options"]) for it in its])
        exp = []
        for it in its:
            vals = []
            for s in S:
                if s == "TRUE" or C.is_pos(s): continue
                d = it["pred"].get(s)
                if not d: continue
                tot = sum(d.values()); vals.append(d.get(it["gold"], 0) / tot)
            exp.append(np.mean(vals) if vals else np.nan)
        m = boot(acc)
        print(f"{c} | {key} | {m[0]:.3f} [{m[1]:.3f}–{m[2]:.3f}] | {rnd:.3f} | {'是' if m[2] < rnd else '否'} | {np.nanmean(exp):.3f}")

print("\n## E 一致性与位置偏好：同题三次呈现内容一致率 / 位置一致率；位置先验模型 vs 最优单策略的对数似然")
print("条件 | 格 | 判定 | ε̂ | 内容一致 | 位置一致 | LL0 | LL最优单 | LL位置先验(−参数数) | 位置先验 − 最优单")
E = {}
for c in CONDS:
    for key in sorted(meta):
        its = [it for it in items.values() if it["key"] == key]
        res = RES[f"{c}_logit|{key}"]
        same_c, same_p = [], []
        posrec = defaultdict(list)  # K → 位置列表
        for it in its:
            K = len(it["options"]); cs, ps = [], []
            for tag, order in C.presentations(it):
                r = out[c][it["uid"]][tag]
                if r.get("letter_mass", 1) < .5: continue
                cs.append(order[r["pick"]]); ps.append(r["pick"]); posrec[K].append(r["pick"])
            if len(cs) >= 2:
                same_c.append(len(set(cs)) == 1); same_p.append(len(set(ps)) == 1)
        llp, npar = 0.0, 0
        for K, ps in posrec.items():
            cnt = np.bincount(ps, minlength=K).astype(float)
            p = cnt / cnt.sum(); llp += float((cnt[cnt > 0] * np.log(p[cnt > 0])).sum()); npar += int((cnt > 0).sum()) - 1
        d = res.get("detail", {})
        ll = res.get("ll") or {}
        if ll:
            best = max(ll.values()); LL0 = best - d["lr_null"]
        else:
            best = LL0 = float("nan")
        E[(c, key)] = dict(v=res["verdict"], eps=d.get("eps"), sc=np.mean(same_c), sp=np.mean(same_p), LL0=LL0, best=best, llp=llp - npar)
        print(f"{c} | {key} | {res['verdict'][:28]} | {d.get('eps', float('nan')) if d.get('eps') is not None else float('nan'):.2f} | {np.mean(same_c):.2f} | {np.mean(same_p):.2f} | {LL0:.1f} | {best:.1f} | {llp - npar:.1f} | {llp - npar - best:+.1f}")
