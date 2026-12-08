"""冻结捷径规则（engine 2e70729 shortcuts.RULES）+ 一条认得改写句的「收到就信消息」规则，在判别组与 val2 mislead 上的得分。
判别组：4 题全对算 1（计分单位）；val2 mislead：两版全对算 1（按外壳分表）。含随机抽选的规则跑 20 个种子取均值。
用法：uv run python _build/lora/shortcut_report.py [数据目录] > 输出.json
"""
import json, random, re, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, read_jsonl
import slab_engine.shortcuts as S

_PA = re.compile(r"已经被我放进(.+?)里了")


def msg_received_pa(it, rng):
    """msg_received 的改写版：多认一种消息句式（判别题保持对的改写句）。其余逻辑不变。"""
    m = [c for _, c in sorted([(x.start(), x.group(1)) for r in S._CLAIM_RES + [_PA] for x in r.finditer(it["story"])])]
    if m and m[-1] in it["options"] and not any(w in it["story"] for w in S._MISS):
        return m[-1]
    return S.see_heuristic(it, rng)


RULES_X = dict(S.RULES, msg_received_pa=msg_received_pa)


def disc_group_scores(disc, seeds=20):
    out = {}
    for name, fn in RULES_X.items():
        v = []
        for seed in range(seeds):
            rng = random.Random(seed)
            v.append(sum(all(fn(q, rng) == q["answer"] for q in g.values()) for g in disc.values()) / len(disc))
        out[name] = sum(v) / seeds
    return out


if __name__ == "__main__":
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA
    disc = defaultdict(dict)
    for i in read_jsonl(d / "val2_disc.jsonl"):
        disc[i["pair_id"]][i["version"]] = i
    val2 = defaultdict(dict)
    for i in read_jsonl(d / "val2.jsonl"):
        if i["qkind"] == "belief":
            val2[(i["shell"], i["pair_id"])][i["version"]] = i
    res = {}
    shells = sorted({k[0] for k in val2})
    for name, fn in RULES_X.items():
        dsc, pr = [], {sh: [] for sh in shells}
        for seed in range(20):
            rng = random.Random(seed)
            dsc.append(sum(all(fn(q, rng) == q["answer"] for q in g.values()) for g in disc.values()) / len(disc))
            for sh in shells:
                gs = [g for (s_, _), g in val2.items() if s_ == sh]
                pr[sh].append(sum(all(fn(q, rng) == q["answer"] for q in g.values()) for g in gs) / len(gs))
        res[name] = {"disc_group": round(sum(dsc) / 20, 4), **{f"val2_pair_{sh}": round(sum(v) / 20, 4) for sh, v in pr.items()}}
    print(json.dumps({"n_disc": len(disc), "n_val2_pairs_per_shell": len(val2) // len(shells), "rules": res}, ensure_ascii=False, indent=1))
