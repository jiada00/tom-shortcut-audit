"""第四轮外审规则复算（coordinating agent：只按外审未见的新验证集判）：
python val_eval.py rules_module.py val_samples.json [pkg3_samples.json]
口径同 review/evaluate24.py（24 排列期望成对分，异常按 1/4 并计数）。输出各阶均值；> .40 标「击穿」（只看新验证集）。"""
import sys, json, importlib.util, collections, itertools, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("m", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
ERR = collections.Counter()


def one(name, f, story, chain, opts, gold):
    acc = 0.0
    P = list(itertools.permutations(opts))
    for o in P:
        try:
            a = f(story, chain, list(o))
        except Exception:
            a = None; ERR[name] += 1
        acc += 1.0 if a == gold else (1.0 / len(o) if a not in o else 0.0)
    return acc / len(P)


def score(S, name, f):
    by = collections.defaultdict(list)
    for p in S:
        by[p["n"]].append(one(name, f, p["x"]["story"], p["chain"], p["x"]["opts"], p["x"]["gold"]) * one(name, f, p["y"]["story"], p["chain"], p["y"]["opts"], p["y"]["gold"]))
    return {n: sum(v) / len(v) for n, v in sorted(by.items())}


V = json.load(open(sys.argv[2]))
P3 = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else None
out, broke = {}, []
for name, f in m.RULES.items():
    v = score(V, name, f); pk = score(P3, name, f) if P3 else {}
    out[name] = dict(val=v, pkg3=pk, err=ERR[name])
    hit = [n for n, s in v.items() if s > 0.40]
    if hit: broke.append((name, hit))
    print(f"{name:40s} 新题 " + "  ".join(f"{n}阶 {s:.3f}" for n, s in v.items()) + ("   | pkg3 " + "  ".join(f"{n}阶 {s:.3f}" for n, s in pk.items()) if pk else "") + (f"  异常 {ERR[name]}" if ERR[name] else "") + ("  ← 击穿" if hit else ""))
print("BROKEN" if broke else "NOT BROKEN", broke)
if len(sys.argv) > 4: json.dump(out, open(sys.argv[4], "w"), ensure_ascii=False, indent=1)
