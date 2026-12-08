"""捷径门：对一组对（x/y）算各基线的成对准确率（x、y 两版都答对）。"""
import re
import replay

def baselines(pairs):
    acc = {}
    def add(name, ok):
        acc.setdefault(name, []).append(ok)
    for p in pairs:
        xs, opts, locs = p["ctx"]["xs"], p["opts"], p["ctx"]["locs"]
        gx, gy = p["x"]["gold"], p["y"]["gold"]
        def both(fx, fy):
            return fx == gx and fy == gy
        add("always_first", both(opts[0], opts[0])); add("always_second", both(opts[1], opts[1]))
        def last_loc(st):
            pos = {l: st.rfind(l) for l in opts}
            return max(pos, key=pos.get) if max(pos.values()) >= 0 else None
        add("last_mentioned_loc", both(last_loc(p["x"]["story"]), last_loc(p["y"]["story"])))
        def last_person_dest(st):
            cast, ev = replay.parse(st)
            lastp = max(cast, key=lambda c: st.rfind(c))
            ds = [e["dest"] for e in ev if e["t"] in ("place", "move") and e["actor"] == lastp]
            return ds[-1] if ds else None
        add("last_person_last_dest", both(last_person_dest(p["x"]["story"]), last_person_dest(p["y"]["story"])))
        def first_loc(st):
            cast, ev = replay.parse(st); return [e["dest"] for e in ev if e["t"] in ("place", "move")][0]
        add("initial_location", both(first_loc(p["x"]["story"]), first_loc(p["y"]["story"])))
        add("answer_nm1_gold", both(p["x"]["gold_nm1"], p["y"]["gold_nm1"]))
        add("answer_reality", both(p["x"]["reality"], p["y"]["reality"]))
        n = p["n"]
        for k in range(1, n):
            add(f"answer_prefix_{k}", both(p["x"]["ladder"][k - 1]["gold"], p["y"]["ladder"][k - 1]["gold"]))
    return {k: sum(v) / len(v) for k, v in acc.items()}

def worst(pairs):
    b = baselines(pairs)
    # 前缀 1..n-2 各算一条；报最大
    return max(b.values()), b
