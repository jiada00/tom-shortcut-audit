"""空跑：三个假答题器（金标 / 恒选 / 随机 / 格式噪声）跑全部冻结考卷；--selftest 即验收。
uv run python _build/evalpack/dryrun.py --selftest
"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import hashlib, json, math, random, sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import score as S

CACHE = Path(_TA_CACHE) / "evalpack"
CONTS = ["red_box", "blue_pantry", "green_bathtub", "red_envelope", "blue_drawer", "green_bottle", "red_cupboard",
         "blue_basket", "green_crate", "red_suitcase", "blue_bucket", "green_container", "red_treasure_chest"]


def load():
    man = json.load(open(HERE / "manifest.json"))
    data = {n: [json.loads(l) for l in open(CACHE / v["frozen_file"])] for n, v in man["datasets"].items()}
    return man, data


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def story_containers(r):
    return sorted(S.extract_containers(r["messages"][0]["content"]))


# ---- 答题器：返回 (输出文本, 该题随机命中期望概率) ----
def a_gold(r, rng):
    return wrap_plain(r)


def wrap_plain(r):
    sc, g = r["scorer"], r["gold"]
    if sc == "gsm8k_num":
        return f"答案：{g}"
    return g


def a_const(r, rng):
    sc = r["scorer"]
    return {"letter": "A", "yesno": "yes", "gsm8k_num": "答案：0", "open_exact": "red_box"}[sc]


def p_const(r):
    sc = r["scorer"]
    return {"letter": r["gold"] == "A", "yesno": r["gold"] == "yes", "gsm8k_num": r["gold"] == "0",
            "open_exact": r["gold"] == "red_box"}[sc] * 1.0


def a_random(r, rng):
    sc = r["scorer"]
    if sc == "letter":
        return rng.choice(r["meta"]["letters"])
    if sc == "yesno":
        return rng.choice(["yes", "no"])
    if sc == "gsm8k_num":
        return f"答案：{rng.randint(0, 1000)}"
    cs = story_containers(r)
    return rng.choice(cs) if cs else rng.choice(CONTS)


def p_random(r):
    sc = r["scorer"]
    if sc == "letter":
        return 1 / len(r["meta"]["letters"])
    if sc == "yesno":
        return 0.5
    if sc == "gsm8k_num":
        return 1 / 1001 if 0 <= int(r["gold"]) <= 1000 else 0.0
    cs = story_containers(r)
    return (1 / len(cs) if r["gold"] in cs else 0.0) if cs else 0.0


def a_noise(r, rng):
    """故意加噪，但答案语义不变（评分必须仍对）。"""
    sc, g = r["scorer"], r["gold"]
    if sc == "letter":
        return rng.choice([f"答案：{g}", f"({g})", f"（{g}）", f"{g}.", f"**{g}**", f" \n{g}\n", f"Answer: {g}",
                           f"{g}. 因为材料里写得很清楚。", f"答案是 {g}"])
    if sc == "gsm8k_num":
        v = int(g)
        return rng.choice([f"先算一算，共 {v+1} 减 1。\n答案：{v}", f"答案：{v:,}", f"答案：{v}.0", f"答案：${v}",
                           f"答案：{v}元", "".join(chr(ord(c) + 0xFEE0) if c.isdigit() else c for c in f"答案：{v}")])
    if sc == "open_exact":
        sp = g.replace("_", " ")
        return rng.choice([f"{sp}", f"The answer is {g}.", f"She will look in the {sp}.", g.upper(), f" {g} \n"])
    return rng.choice([g.capitalize(), g.capitalize() + ".", f"{g}, I think.", f"  {g}\n"])


def a_bad_noise(r, rng):
    """含糊/多答/空输出：一律必须判错。"""
    sc = r["scorer"]
    if sc == "letter":
        L = r["meta"]["letters"]
        return rng.choice(["", f"{L[0]}和{L[1]}", f"{L[0]}, {L[1]}", "我不知道", f"答案：{L[0]} 或 {L[1]}"])
    if sc == "gsm8k_num":
        return rng.choice(["", "答案：数字", "不知道"])
    if sc == "open_exact":
        return rng.choice(["", "I don't know", "red_box or blue_pantry"])
    return rng.choice(["", "yes and no", "maybe"])


def run(rows, ans, seed=0):
    rng = random.Random(seed)
    return sum(S.score(r["scorer"], r["gold"], ans(r, rng), r["meta"]) for r in rows)


def report(man, data):
    out = {}
    for n, rows in data.items():
        N = len(rows)
        exp_r = sum(p_random(r) for r in rows)
        sd_r = math.sqrt(sum(p_random(r) * (1 - p_random(r)) for r in rows))
        exp_c = sum(p_const(r) for r in rows)
        accs = [run(rows, a_random, s) for s in range(20)]
        out[n] = {"n": N, "gold": run(rows, a_gold) / N, "const": run(rows, a_const) / N, "const_expected": exp_c / N,
                  "random_mean20": sum(accs) / 20 / N, "random_expected": exp_r / N, "random_se": sd_r / N,
                  "random_z": [(a - exp_r) / sd_r if sd_r else 0.0 for a in accs[:1]][0],
                  "noise": run(rows, a_noise) / N, "bad_noise": run(rows, a_bad_noise) / N}
    return out


def selftest():
    man, data = load()
    errs = []
    # 1 判分器反例
    bad = S.run_cases()
    errs += [f"case {b}" for b in bad]
    # 2 manifest 哈希与磁盘一致
    if sha(HERE / "prompts.py") != man["prompts_py_sha256"]:
        errs.append("prompts.py hash")
    for n, v in man["datasets"].items():
        if sha(CACHE / v["frozen_file"]) != v["frozen_sha256"]:
            errs.append(f"{n} frozen hash")
        if sha(HERE / "ids" / f"{n}.txt") != v["ids_sha256"]:
            errs.append(f"{n} ids hash")
        for p, h in v["raw_files"].items():
            if sha(CACHE / "raw" / p) != h:
                errs.append(f"{n} raw {p} hash")
        rows = data[n]
        if len(rows) != v["n"]:
            errs.append(f"{n} count")
        if [r["id"] for r in rows] != (HERE / "ids" / f"{n}.txt").read_text().split():
            errs.append(f"{n} ids mismatch")
        for r in rows:
            for k in ("id", "source", "messages", "gold", "scorer", "gen"):
                if k not in r:
                    errs.append(f"{n} {r.get('id')} missing {k}")
    # 3 空跑
    rep = report(man, data)
    for n, x in rep.items():
        if x["gold"] != 1.0:
            errs.append(f"{n} gold {x['gold']}")
        if x["noise"] != 1.0:
            errs.append(f"{n} noise {x['noise']}")
        if x["bad_noise"] != 0.0:
            errs.append(f"{n} bad_noise {x['bad_noise']}")
        if abs(x["random_mean20"] - x["random_expected"]) > 3 * x["random_se"] + 1e-9:
            errs.append(f"{n} random off: {x['random_mean20']:.3f} vs {x['random_expected']:.3f}±{x['random_se']:.3f}")
        if abs(x["const"] - x["const_expected"]) > 1e-9:
            errs.append(f"{n} const {x['const']} != {x['const_expected']}")
    for e in errs:
        print("ERR", e)
    print("SELFTEST OK" if not errs else f"SELFTEST FAIL ({len(errs)})")
    return not errs


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        ok = selftest()
        sys.exit(0 if ok else 1)
    man, data = load()
    rep = report(man, data)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
