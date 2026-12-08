"""开发样题：每阶 4 对，x/y 两版各一个文件（互不相见），钥匙另存仓内 dev_key.json。用法：python build_dev.py <输出目录>"""
import json, sys, random
import gen, gates, scan, replay
out = sys.argv[1]
key, files = {}, {"x": [], "y": []}
for n in range(3, 11):
    ps, _ = gen.gen_set(n, 4, 900000 + n * 1000)
    for p in ps:
        for ver in "xy":
            d = p[ver]; st = d["story"]
            assert not scan.scan(st), scan.scan(st)
            sents = [s for s in st.split("。") if s]
            numbered = "\n".join(f"[{i+1}] {s}。" for i, s in enumerate(sents))
            sid = f"{p['pair_id']}{ver}"
            opts = p["opts"]
            files[ver].append(f"### 题 {sid}\n{numbered}\n问题：{d['question']}\nA. {opts[0]}\nB. {opts[1]}\n")
            cast, ev = replay.parse(st); _, obs = replay._run(cast, ev, [cast[0]])
            key[sid] = dict(gold="AB"[opts.index(d["gold"])], reality=d["reality"],
                            seen={str(i + 3): sorted(o) for i, (e, o) in enumerate(zip(ev, obs)) if e["t"] in ("place", "move")},
                            moves={str(i + 3): e["text"] for i, e in enumerate(ev) if e["t"] in ("place", "move")}, z=p["ctx"]["z"])
for ver in "xy":
    random.Random(1).shuffle(files[ver])
    open(f"{out}/dev_{ver}.md", "w").write("\n".join(files[ver]))
json.dump(key, open("dev_key.json", "w"), ensure_ascii=False, indent=1)
print({v: len(f) for v, f in files.items()})
