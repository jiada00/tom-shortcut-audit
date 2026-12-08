"""冻结考卷：固定种子分层抽样 → $TOMAUDIT_CACHE/evalpack/frozen/*.jsonl + ids/*.txt + manifest.json。
抽样在任何模型看过之前完成，此后不改。重跑必须产出逐字节相同的文件（selftest 校验哈希）。
用法：uv run --with pandas --with pyarrow python _build/evalpack/freeze.py
"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import csv, glob, hashlib, json, os, random, re, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import prompts as P

SEED = 20261202
CACHE = Path(_TA_CACHE) / "evalpack"
RAW, FROZEN = CACHE / "raw", CACHE / "frozen"
LETTERS = "ABCDEFGHIJKLMNO"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def alloc(sizes, n):
    """各层尽量均分 n，层不够大则封顶，余量再分给还有余地的层；余数按层名顺序（确定性）。"""
    keys = sorted(sizes)
    out = {k: 0 for k in keys}
    left = n
    while left > 0:
        open_ = [k for k in keys if out[k] < sizes[k]]
        if not open_:
            break
        q, r = divmod(left, len(open_))
        for i, k in enumerate(open_):
            give = min(q + (1 if i < r else 0), sizes[k] - out[k])
            out[k] += give
            left -= give
    return out


def stratified(items, key, n, tag):
    strata = defaultdict(list)
    for it in items:
        strata[key(it)].append(it)
    al = alloc({k: len(v) for k, v in strata.items()}, n)
    chosen = []
    for k in sorted(strata, key=str):
        rng = random.Random(f"{SEED}|{tag}|{k}")
        pool = sorted(strata[k], key=lambda x: x["_id"])
        chosen += rng.sample(pool, al[k])
    chosen.sort(key=lambda x: x["_id"])
    return chosen, {str(k): al[k] for k in sorted(strata, key=str)}


def mc_options(opts):
    return "\n".join(f"{LETTERS[i]}. {o}" for i, o in enumerate(opts))


def row(id_, source, content, gold, scorer, gen, meta):
    return {"id": id_, "source": source, "messages": [{"role": "user", "content": content}],
            "gold": gold, "scorer": scorer, "gen": gen, "meta": meta}


# ───────── CMMLU ─────────
def build_cmmlu():
    pool = []
    for f in sorted(glob.glob(str(RAW / "cmmlu_x/test/*.csv"))):
        subj = Path(f).stem
        for i, r in enumerate(csv.DictReader(open(f, encoding="utf-8"))):
            pool.append({"_id": f"cmmlu-{subj}-{i:04d}", "subj": subj, "r": r})
    ch, st = stratified(pool, lambda x: x["subj"], 1000, "cmmlu")
    rows = [row(x["_id"], "cmmlu", P.CMMLU.format(q=x["r"]["Question"], **{k: x["r"][k] for k in "ABCD"}),
                x["r"]["Answer"].strip(), "letter", P.GEN_LETTER, {"letters": "ABCD", "subject": x["subj"]}) for x in ch]
    return rows, st, [f"cmmlu_x/{Path(f).name}" for f in []]


# ───────── GSM8K ─────────
def build_gsm8k():
    import pandas as pd
    df = pd.read_parquet(RAW / "gsm8k/main/test-00000-of-00001.parquet")
    pool = [{"_id": f"gsm8k-test-{i:04d}", "q": r.question, "a": r.answer} for i, r in enumerate(df.itertuples())]
    rng = random.Random(f"{SEED}|gsm8k")
    ch = sorted(rng.sample(pool, 500), key=lambda x: x["_id"])
    rows = [row(x["_id"], "gsm8k", P.GSM8K.format(q=x["q"]), x["a"].split("####")[-1].strip().replace(",", ""),
                "gsm8k_num", P.GEN_GSM, {}) for x in ch]
    return rows, {"all": 500}


# ───────── ToMi ─────────
def build_tomi():
    T = RAW / "tomi_zip/tomi_balanced_story_types/fb_all_test"
    lines = open(str(T) + ".txt", encoding="utf-8").read().split("\n")
    trace = open(str(T) + ".trace", encoding="utf-8").read().strip().split("\n")
    pool, story, qi = [], [], 0
    for l in lines:
        if not l:
            continue
        txt = l.split(" ", 1)[1]
        if "\t" in txt:
            q, a, _ = txt.split("\t")
            t = trace[qi].split(",")
            pool.append({"_id": f"tomi-test-{qi:04d}", "story": "\n".join(story), "q": q, "a": a,
                         "qtype": t[-2], "stype": t[-1]})
            qi += 1
            story = []
        else:
            story.append(txt)
    assert qi == len(trace)
    ch, st = stratified(pool, lambda x: x["qtype"], 200, "tomi")
    rows = [row(x["_id"], "tomi", P.EN_OPEN.format(story=x["story"], question=x["q"]), x["a"], "open_exact",
                P.GEN_OPEN, {"qtype": x["qtype"], "stype": x["stype"]}) for x in ch]
    return rows, st


# ───────── Hi-ToM（阶 ≤2）─────────
def build_hitom():
    d = json.load(open(RAW / "hitom/Hi-ToM_data/Hi-ToM_data.json"))["data"]
    pool = []
    for i, x in enumerate(d):
        if x["question_order"] > 2:
            continue
        pool.append({"_id": f"hitom-{i:04d}", "x": x})
    ch, st = stratified(pool, lambda p: (p["x"]["question_order"], p["x"]["story_length"], p["x"]["deception"]), 200, "hitom")
    rows = []
    for p in ch:
        x = p["x"]
        opts = re.split(r"(?:^|, )[A-O]\. ", x["choices"])[1:]
        assert x["answer"] in opts, (p["_id"], x["answer"])
        note = x["prompt"][x["prompt"].index("Note: You should assume"):].strip()
        story = x["story"].strip() + "\n\n" + note
        rows.append(row(p["_id"], "hitom", P.EN_MC.format(letters=f"A–{LETTERS[len(opts)-1]}", story=story,
                        question=x["question"], options=mc_options(opts)),
                        LETTERS[opts.index(x["answer"])], "letter", P.GEN_LETTER,
                        {"letters": LETTERS[:len(opts)], "order": x["question_order"], "length": x["story_length"],
                         "deception": x["deception"], "answer_text": x["answer"]}))
    return rows, st


# ───────── SimpleToM（三问集 67/67/66）─────────
def build_simpletom():
    rows, st = [], {}
    for k, (name, n) in enumerate([("mental-state", 67), ("behavior", 67), ("judgment", 66)]):
        pool = []
        for l in open(RAW / f"SimpleToM/{name}-qa/test.jsonl", encoding="utf-8"):
            x = json.loads(l)
            pool.append({"_id": f"simpletom-{name}-{x['id']}", "x": x, "sev": re.search(r"sev(\d)", x["id"]).group(1)})
        ch, s = stratified(pool, lambda p: p["sev"], n, f"simpletom-{name}")
        st[name] = s
        for p in ch:
            x = p["x"]
            opts = x["choices"]["text"]
            rows.append(row(p["_id"], f"simpletom-{name}", P.EN_MC.format(
                letters="/".join(LETTERS[:len(opts)]), story=x["story"], question=x["question"].strip(),
                options=mc_options(opts)), x["answerKey"], "letter", P.GEN_LETTER,
                {"letters": LETTERS[:len(opts)], "qset": name, "sev": p["sev"], "scenario": x["scenario_name"]}))
    return rows, st


# ───────── FANToM（short 版；仅有唯一金标、可规则判分的问法）─────────
def build_fantom():
    F = RAW / "fantom"
    rows, st = [], {}

    pool = []
    for acc in ("accessible", "inaccessible"):
        for i, x in enumerate(json.load(open(F / f"short_belief_choice_{acc}_fantom.json"))):
            pool.append({"_id": f"fantom-bc-{acc}-{i:04d}", "x": x, "stratum": (acc, x["tom_type"].split(":")[0])})
    ch, s = stratified(pool, lambda p: p["stratum"], 100, "fantom-bc")
    st["belief_choice"] = s
    for p in ch:
        x = p["x"]
        opts = [re.sub(r"^\([a-z]\)\s*", "", c).strip() for c in x["choices_list"]]
        qtext = x["question"].split("\n")[0].strip()
        rows.append(row(p["_id"], "fantom-belief_choice", P.EN_MC.format(letters="A/B", story=x["context"].strip(),
                        question=qtext, options=mc_options(opts)), "AB"[x["correct_answer"]], "letter", P.GEN_LETTER,
                        {"letters": "AB", "access": p["stratum"][0], "tom_type": x["tom_type"], "set_id": x["set_id"]}))

    for kind, n in (("answerability", 50), ("infoaccessibility", 50)):
        pool = []
        for acc in ("accessible", "inaccessible"):
            for i, x in enumerate(json.load(open(F / f"short_{kind}_binary_{acc}_fantom.json"))):
                g = x["correct_answer"].split(":")[0]
                if g not in ("yes", "no"):
                    continue
                pool.append({"_id": f"fantom-{kind[:3]}-{acc}-{i:04d}", "x": x, "g": g, "acc": acc})
        ch, s = stratified(pool, lambda p: p["g"], n, f"fantom-{kind}")
        st[kind] = s
        for p in ch:
            x = p["x"]
            if kind == "answerability":
                qt = f"Question asked in the conversation: {x['fact_question']}\n{x['question']}"
            else:
                qt = f"Information: {x['fact_answer']}\n{x['question']}"
            rows.append(row(p["_id"], f"fantom-{kind}", P.EN_YN.format(story=x["context"].strip(), question=qt),
                            p["g"], "yesno", P.GEN_YN, {"access": p["acc"], "set_id": x["set_id"]}))
    return rows, st


SOURCES = {
 "cmmlu": dict(url="https://modelscope.cn/datasets/opencompass/cmmlu (official: https://github.com/haonan-li/CMMLU)",
   version="cmmlu_v1_0_1.zip (test split)", license="CC BY-NC 4.0", n=1000, files=["cmmlu/cmmlu_v1_0_1.zip"],
   note="按学科均衡抽样；评测用，不再分发原题"),
 "gsm8k": dict(url="https://modelscope.cn/datasets/AI-ModelScope/gsm8k (official: https://github.com/openai/grade-school-math)",
   version="main/test (1319 题)", license="MIT", n=500, files=["gsm8k/main/test-00000-of-00001.parquet"], note="test 集简单随机抽样"),
 "tomi": dict(url="https://github.com/facebookresearch/ToMi", version="git dea2bca9b366c41cdab0bd717353cc02453e193e, tomi_balanced_story_types.zip fb_all_test",
   license="CC BY-NC 4.0 (仓库 LICENSE)", n=200, files=["tomi_gh/tomi_balanced_story_types.zip"],
   note="Le et al. 2019 EMNLP；按题型 9 层分层；自由作答，判分=地点名精确匹配（见 score.py）"),
 "hitom": dict(url="https://github.com/ying-hui-he/Hi-ToM_dataset", version="git 4279d3f783ff4f3b9fcced2a2fec9f6328683f82, Hi-ToM_data.json",
   license="Apache-2.0", n=200, files=["hitom/Hi-ToM_data/Hi-ToM_data.json"],
   note="仅取阶 0–2；(阶×故事长度×是否欺骗) 18 层分层；用原数据逐字的 Note 说明段；原 prompt 的 CoT 指令换成只输出字母"),
 "simpletom": dict(url="https://modelscope.cn/datasets/allenai/SimpleToM (official: https://huggingface.co/datasets/allenai/SimpleToM)",
   version="魔搭镜像 test.jsonl ×3 问集", license="ODC-BY", n=200,
   files=["SimpleToM/mental-state-qa/test.jsonl", "SimpleToM/behavior-qa/test.jsonl", "SimpleToM/judgment-qa/test.jsonl"],
   note="mental-state/behavior/judgment 三问集 67/67/66，各按 sev 分层；选项顺序用数据原序，金标为原 answerKey"),
 "fantom": dict(url="https://modelscope.cn/datasets/clembench-playpen/fantom (非官方镜像；官方 https://github.com/skywalker023/fantom / HF skywalker023/FANToM)",
   version="魔搭镜像 short_*_fantom.json；HF 本机不通，未与官方逐字比对", license="MIT (数据集 README)", n=200,
   files=[f"fantom/short_{k}_{a}_fantom.json" for k in ("belief_choice", "answerability_binary", "infoaccessibility_binary")
          for a in ("accessible", "inaccessible")],
   note="short 版；belief_choice 100（可达性×阶分层）+ answerability_binary 50 + infoaccessibility_binary 50（yes/no 各半；去掉 no:long 之外的非 yes/no 金标——no:long 记 no）"),
}


def main():
    FROZEN.mkdir(parents=True, exist_ok=True)
    (HERE / "ids").mkdir(exist_ok=True)
    builders = {"cmmlu": build_cmmlu, "gsm8k": build_gsm8k, "tomi": build_tomi, "hitom": build_hitom,
                "simpletom": build_simpletom, "fantom": build_fantom}
    man = {"seed": SEED, "prompts_py_sha256": sha(HERE / "prompts.py"),
           "decoding": "同提示、非思考（enable_thinking=false）、贪心（temperature=0）；各行 gen 字段给 max_tokens",
           "datasets": {}}
    for name, fn in builders.items():
        out = fn()
        rows, strata = out[0], out[1]
        assert len({r["id"] for r in rows}) == len(rows) == SOURCES[name]["n"], (name, len(rows))
        fp = FROZEN / f"{name}.jsonl"
        with open(fp, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
        (HERE / "ids" / f"{name}.txt").write_text("\n".join(r["id"] for r in rows) + "\n")
        s = SOURCES[name]
        man["datasets"][name] = {
            "url": s["url"], "version": s["version"], "license": s["license"], "note": s["note"],
            "n": len(rows), "strata": strata, "frozen_file": f"frozen/{name}.jsonl", "frozen_sha256": sha(fp),
            "ids_file": f"_build/evalpack/ids/{name}.txt", "ids_sha256": sha(HERE / "ids" / f"{name}.txt"),
            "raw_files": {p: sha(RAW / p) for p in s["files"]},
            "gold_dist": dict(Counter(r["gold"] for r in rows).most_common(8)),
        }
        print(name, len(rows), man["datasets"][name]["frozen_sha256"][:12])
    (HERE / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
