"""第四步：切三份题集、封存、机器验收（判据见 docs/experiments/exp001-0a-question-set/readme.md）。

- build  出开发 / 验收集 + G 组材料 + 人审单，跑 A1–A5
- seal   出封存集到仓外，只打印计数与哈希；仓里只留清单
封存集的内容任何时候都不打印、不回显。
"""
from __future__ import annotations

import hashlib
import json
import random
import secrets
import subprocess
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from .gen import generate
from .gmat import generate_g
from .score import oracle, pair_scores
from .shells import SHELLS
from .shortcuts import RULES

PKG = Path(__file__).parent


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def source_hash() -> str:
    h = hashlib.sha256()
    for f in sorted(PKG.glob("*.py")):
        h.update(f.name.encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


def _git_head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=PKG, capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def make_split(split: str, n: int, seed0: int) -> list[dict]:
    return generate(n, seed0, splits=(split,), shells=tuple(SHELLS))


def _key(it):
    return (it["story"], it["question"])


def integrity(items: list[dict]) -> dict:
    """A1 判分自洽 + 同份去重 + 计数。不含任何题面内容，可用于封存集。"""
    r = pair_scores(items, oracle)
    pairs = Counter((it["shell"], it["type"]) for it in items if it.get("main") and it["version"] == "x")
    keys = Counter(_key(it) for it in items)
    return {
        "items": len(items),
        "pairs": sum(pairs.values()),
        "pairs_story": sum(v for (sh, _), v in pairs.items() if sh == "story"),
        "pairs_by_group": {f"{sh}/{t}": v for (sh, t), v in sorted(pairs.items())},
        "oracle_min": min(r.values()),
        "dup_within": sum(v - 1 for v in keys.values() if v > 1),
        "splits": sorted({it["split"] for it in items}),
    }


def shortcut_table(items: list[dict]) -> dict:
    blocks = defaultdict(list)
    for it in items:
        blocks[it["shell"]].append(it)
    return {sh: {name: pair_scores(its, fn)["ALL"] for name, fn in RULES.items()} for sh, its in sorted(blocks.items())}


def judge_a4(table: dict) -> tuple[bool, list[str]]:
    bad = []
    for sh, row in table.items():
        top = max(row.values())
        others = sorted(row.values())[:-1]
        if top > 0.40:
            bad.append(f"{sh}: 最强捷径 {top} > 0.40")
        if others and max(others) > 0.30:
            bad.append(f"{sh}: 次强捷径 {max(others)} > 0.30")
        if row["first_option"] != 0:
            bad.append(f"{sh}: first_option = {row['first_option']}")
    return not bad, bad


def _sheet_check50(dev: list[dict], rng: random.Random) -> str:
    pick = rng.sample(dev, 50)
    out = ["# 0a 题集 · 人工核对 50 题（判据 A6：零错）\n", "每题看故事，判断「答案」对不对；错了在末行写原因。\n"]
    for n, it in enumerate(pick, 1):
        out.append(f"## {n}. [{it['shell']}/{it['type']}/{it['qkind']}] {it['pair_id']} {it['version']}\n")
        out.append(f"```\n{it['story']}\n```\n")
        out.append(f"- 问：{it['question']}\n- 选项：{' / '.join(it['options'])}\n- 答案：**{it['answer']}**\n- 核对：☐ 对　☐ 错（原因：　　）\n")
    return "\n".join(out)


def _sheet_review20(dev: list[dict], rng: random.Random) -> str:
    by_pair = defaultdict(list)
    for it in dev:
        if it.get("main"):
            by_pair[it["pair_id"]].append(it)
    groups = defaultdict(list)
    for pid, its in by_pair.items():
        groups[(its[0]["shell"], its[0]["type"])].append(pid)
    keys = sorted(groups)
    rng.shuffle(keys)
    chosen = [rng.choice(groups[k]) for k in keys[:20]]
    out = ["# 0a 题集 · 人审 20 对（判据 A7：像不像故事、逆转写得对不对）\n"]
    for n, pid in enumerate(chosen, 1):
        x, y = sorted(by_pair[pid], key=lambda i: i["version"])
        out.append(f"## {n}. [{x['shell']}/{x['type']}] {pid}\n\n问：{x['question']}　选项：{' / '.join(x['options'])}\n")
        for it in (x, y):
            out.append(f"**{it['version']} 版 → {it['answer']}**\n\n```\n{it['story']}\n```\n")
        out.append("- 像故事：☐ 像　☐ 不像　- 逆转对：☐ 对　☐ 错　- 备注：\n")
    return "\n".join(out)


def build(out: Path, n_dev: int, n_val: int, n_g: int, prereg: Path, seed0: int = 0) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    dev, val = make_split("dev", n_dev, seed0), make_split("val", n_val, seed0)
    gs = generate_g(n_g, seed0)
    files = {}
    for name, rows in (("dev.jsonl", dev), ("val.jsonl", val), ("gmat_train.jsonl", gs)):
        with open(out / name, "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        files[name] = sha256_file(out / name)
    rng = random.Random(seed0)
    (out / "check50.md").write_text(_sheet_check50(dev, rng))
    (out / "review20.md").write_text(_sheet_review20(dev, rng))

    fam = {sp: {it["family"] for it in its} for sp, its in (("dev", dev), ("val", val))}
    default_gen = generate(30)
    table_val = shortcut_table(val)
    a4_ok, a4_bad = judge_a4(table_val)
    integ = {"dev": integrity(dev), "val": integrity(val)}
    checks = {
        "A1": all(v["oracle_min"] == 1.0 for v in integ.values()),
        "A2": not (fam["dev"] & fam["val"]) and all(it["split"] != "sealed" for it in default_gen),
        "A3": all(v["dup_within"] == 0 for v in integ.values()) and not ({_key(i) for i in dev} & {_key(i) for i in val}),
        "A4": a4_ok,
        "A5": integ["val"]["pairs_story"] >= 500 and integ["val"]["splits"] == ["val"],
    }
    rep = {
        "date": date.today().isoformat(), "git_head": _git_head(), "source_sha256": source_hash(),
        "prereg_sha256": sha256_file(prereg), "seed0": seed0, "n": {"dev": n_dev, "val": n_val, "gmat": n_g},
        "files_sha256": files, "integrity": integ, "families": {k: len(v) for k, v in fam.items()},
        "shortcuts_val": table_val, "shortcuts_dev": shortcut_table(dev), "a4_failures": a4_bad,
        "gmat_sets": len(gs), "checks": checks,
    }
    (out / "audit.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    return rep


def seal(cache_dir: Path, n: int, prereg: Path, build_dir: Path, manifest_out: Path) -> dict:
    """出封存集。种子现场随机、只存仓外；仓里清单只有哈希与计数。"""
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / "sealed.jsonl"
    if target.exists():
        raise SystemExit(f"{target} 已存在：封存集只生成一次。确需重出请另开版本目录。")
    seed0 = secrets.randbelow(2**62) + 10**6
    items = make_split("sealed", n, seed0)
    with open(target, "w") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    integ = integrity(items)
    others = []
    for name in ("dev.jsonl", "val.jsonl"):
        others += [json.loads(l) for l in open(build_dir / name)]
    fam_other = {it["family"] for it in others}
    cross_dup = len({_key(i) for i in items} & {_key(i) for i in others})
    fam_overlap = len({it["family"] for it in items} & fam_other)
    del items, others
    secret = {"seed0": seed0, "n": n}
    (cache_dir / "seed.json").write_text(json.dumps(secret))
    man = {
        "version": cache_dir.name, "date": date.today().isoformat(), "git_head": _git_head(),
        "source_sha256": source_hash(), "prereg_sha256": sha256_file(prereg),
        "sealed_sha256": sha256_file(target), "seed_commit_sha256": hashlib.sha256(json.dumps(secret).encode()).hexdigest(),
        "location": f"$TOMAUDIT_CACHE/sealed/{cache_dir.name}/sealed.jsonl（仓外，任何模型不读）",
        "n_per_group": n, "items": integ["items"], "pairs": integ["pairs"], "pairs_story": integ["pairs_story"],
        "checks": {"A1_oracle_min": integ["oracle_min"], "A2_family_overlap_with_dev_val": fam_overlap,
                   "A3_dup_within": integ["dup_within"], "A3_dup_with_dev_val": cross_dup,
                   "splits": integ["splits"]},
    }
    manifest_out.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n")
    return man
