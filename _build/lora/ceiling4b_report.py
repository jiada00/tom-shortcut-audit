"""ceiling4b 出数：两臂 50 题（16k 上限，截断/无效按错），分格成对正确率、准确率、截断率、有效率，并按四类挑展示题。输出 JSON 到 stdout。"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, collections, random
D = _os.path.join(_TA_CACHE, "exp014/ceiling4b/")
I = {}
for l in open(_os.path.join(_TA_CACHE, "exp023/ceiling/items.jsonl")):
    r = json.loads(l); I[r["id"]] = r
def load(n):
    return {r["id"]: r for r in map(json.loads, open(D + n)) if r["status"] == "ok"}
arms = {"LoRA": load("m_s11_16k.jsonl"), "基座": load("b0_16k.jsonl")}
def cell(i): return I[i]["type"] + str(I[i]["tier"])
def corr(a, i): return a[i]["parsed"]["idx"] is not None and a[i]["parsed"]["idx"] == I[i]["gold"]
def trunc(a, i): return a[i]["out_tok"] >= 16000 or a[i].get("finish") == "length"
out = {}
ids = sorted(arms["LoRA"])
for n, a in arms.items():
    pairs = collections.defaultdict(list)
    for i in ids: pairs[(cell(i), I[i]["pair"])].append(i)
    cs = collections.defaultdict(lambda: [0, 0])
    for (c, p), v in pairs.items():
        cs[c][1] += 1; cs[c][0] += all(corr(a, i) for i in v)
    vp = [(c, v) for (c, p), v in pairs.items() if all(a[i]["parsed"]["idx"] is not None for i in v)]
    out[n] = dict(item_acc=sum(corr(a, i) for i in ids) / len(ids), pair_acc=sum(x[0] for x in cs.values()) / sum(x[1] for x in cs.values()),
                  cell_pair={c: f"{x[0]}/{x[1]}" for c, x in sorted(cs.items())}, trunc=sum(trunc(a, i) for i in ids), valid=sum(a[i]["parsed"]["idx"] is not None for i in ids),
                  valid_pairs=len(vp), valid_pair_acc=(sum(all(corr(a, i) for i in v) for c, v in vp) / len(vp)) if vp else None,
                  mean_tok=sum(a[i]["out_tok"] for i in ids) / len(ids), reused=sum(1 for i in ids if a[i].get("reused_from")))
cat = collections.defaultdict(list)
for i in ids:
    L, B = corr(arms["LoRA"], i), corr(arms["基座"], i)
    cat[("LoRA对基座错" if L and not B else "都对" if L and B else "都错" if not L and not B else "LoRA错基座对")].append(i)
out["cats"] = {k: len(v) for k, v in cat.items()}
rng = random.Random(20261208)
pick = {}
for k, n in (("LoRA对基座错", 4), ("都对", 2), ("都错", 2), ("LoRA错基座对", 2)):
    pool = sorted(cat[k]); pick[k] = rng.sample(pool, min(n, len(pool)))
out["pick"] = pick
print(json.dumps(out, ensure_ascii=False, indent=1))
