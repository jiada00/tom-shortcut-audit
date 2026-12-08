"""评审② 复算 3：lk F0≠正解题上，正解与第三选项各被哪些表内策略支持；正解胜第三选项是否可由某条表内捷径解释。"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, sys
from collections import defaultdict, Counter
import numpy as np
FP = _os.path.join(_TA_ROOT, "_build/fprint")
sys.path.insert(0, FP)
import classify as C
items = [json.loads(l) for l in open(f"{FP}/set/diag.jsonl")]
meta = json.load(open(f"{FP}/set/strategies.json"))
CONDS = ["q3-8b", "q35-4b", "q35-9b", "q35-4b-base", "q35-9b-base"]
out = {}
for c in CONDS:
    by = defaultdict(dict)
    for l in open(f"{FP}/out/{c}_logit.jsonl"):
        r = json.loads(l); by[r["base"]][r["pres"]] = r
    out[c] = by
def cscore(it, c):
    K = len(it["options"]); acc = np.zeros(K)
    for tag, order in C.presentations(it):
        sc = np.array(out[c][it["uid"]][tag]["scores"]); sc -= sc.mean()
        for j, o in enumerate(order): acc[o] += sc[j]
    return acc / 3
for key in ["lk:k1", "lk:k3"]:
    S = [s for s in meta[key]["strategies"] if s != "TRUE" and not C.is_pos(s)]
    f0 = {"lk:k1": "D·截到k−1"}.get(key, "F0·只答0层")
    cg, ct = Counter(), Counter(); n = 0
    per = {c: defaultdict(list) for c in CONDS}
    for it in items:
        if it["key"] != key: continue
        d = it["pred"][f0]; fo = max(d, key=d.get)
        if fo == it["gold"]: continue
        third = [o for o in it["options"] if o not in (fo, it["gold"])][0]
        n += 1
        for s in S:
            p = it["pred"].get(s) or {}
            if p.get(it["gold"], 0) > 0: cg[s] += 1
            if p.get(third, 0) > 0: ct[s] += 1
        for c in CONDS:
            sc = cscore(it, c); g = it["options"].index(it["gold"]); t = it["options"].index(third)
            for s in S:
                p = it["pred"].get(s) or {}
                if p.get(it["gold"], 0) == 1.0 and p.get(third, 0) == 0: per[c][s].append(sc[g] > sc[t])
            per[c]["_all"].append(sc[g] > sc[t])
            # 只看正解不被任何点预测捷径（除 TRUE）单独偏向的题：正解与第三项支持相同
            sg = sum((it["pred"].get(s) or {}).get(it["gold"], 0) for s in S); st = sum((it["pred"].get(s) or {}).get(third, 0) for s in S)
            per[c]["_supp_g<=t"].append(sc[g] > sc[t]) if sg <= st else None
    print(key, "F0≠正解题数", n)
    print("  支持正解的策略（题数）:", dict(cg.most_common()))
    print("  支持第三项的策略（题数）:", dict(ct.most_common()))
    for c in CONDS:
        print("  ", c, {k: f"{np.mean(v):.2f}/{len(v)}" for k, v in per[c].items()})
