"""回放器 vs 账本：全部题（主问、前缀、现实、感知控制）逐项对。"""
import sys, json
import gen, replay

def check_pair(p):
    xs = p["ctx"]["xs"]; bad = []
    for ver in "xy":
        d = p[ver]; st = d["story"]
        if replay.gold(st, xs) != d["gold"]: bad.append((p["pair_id"], ver, "main"))
        if replay.gold(st, xs[1:]) != d["gold_nm1"]: bad.append((p["pair_id"], ver, "nm1"))
        if replay.reality(st) != d["reality"]: bad.append((p["pair_id"], ver, "reality"))
        for l in d["ladder"]:
            if replay.gold(st, xs[:l["k"]]) != l["gold"]: bad.append((p["pair_id"], ver, f"ladder{l['k']}"))
        for pc in d["pcs"]:
            q = pc["q"]; mtxt = q[1:q.index("」")]; who = q[q.index("」这件事发生时，") + len("」这件事发生时，"):q.index("看见了吗")]
            if replay.saw(st, mtxt + "。".rstrip("。"), who) != pc["gold_yes"]: bad.append((p["pair_id"], ver, "pc"))
    return bad

if __name__ == "__main__":
    tot = bad = 0
    for n in range(3, 11):
        ps, tries = gen.gen_set(n, 40, 5000 + n * 100000)
        for p in ps:
            tot += 1; b = check_pair(p); bad += len(b)
            if b: print(b)
        print(n, "tries", tries)
    print("pairs", tot, "mismatches", bad)
