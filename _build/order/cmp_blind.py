"""对比盲答与钥匙。用法：python cmp_blind.py <agent transcript jsonl> ..."""
import json, sys, collections
key = json.load(open("dev_key.json"))
rows = []
for f in sys.argv[1:]:
    last = None
    for l in open(f):
        d = json.loads(l)
        m = d.get("message", {})
        if d.get("type") == "assistant" and isinstance(m.get("content"), list):
            t = "".join(c.get("text", "") for c in m["content"] if c.get("type") == "text")
            if t.strip(): last = (last or "") + "\n" + t
    for l in last.splitlines():
        l = l.strip()
        if l.startswith("{"):
            try: rows.append(json.loads(l))
            except Exception: pass
stat = collections.defaultdict(lambda: [0, 0, 0, 0, 0])  # n, info不足, 答案不符, 感知条数, 感知不符
for r in rows:
    k = key[r["id"]]; n = int(r["id"][1:r["id"].index("-")])
    s = stat[n]; s[0] += 1
    if r["answer"] == "信息不足": s[1] += 1
    elif r["answer"] != k["gold"]: s[2] += 1; print("答案不符", r["id"], r["answer"], k["gold"], r.get("ambiguous"))
    for idx, names in k["seen"].items():
        s[3] += 1
        got = set(r["seen"].get(idx, [])); want = set(names)
        if got != want:
            s[4] += 1
            print("  感知不符", r["id"], idx, k["moves"][idx], "缺", sorted(want - got), "多", sorted(got - want))
    if r.get("ambiguous"): print("含糊", r["id"], r["ambiguous"])
for n in sorted(stat): print(n, dict(zip(["题数", "信息不足", "答案不符", "感知条", "感知不符"], stat[n])))
