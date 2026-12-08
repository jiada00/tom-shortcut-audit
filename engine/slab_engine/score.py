"""判分：一对 = 两版；主结果 = 两版各自选中正确答案。随机线 25%。"""
from __future__ import annotations

import random
from collections import defaultdict


def pair_scores(items: list[dict], answer_fn, seed: int = 0) -> dict:
    """answer_fn(item, rng) -> option。返回按型与总体的两版全对率，以及控制题准确率。"""
    rng = random.Random(seed)
    by_pair = defaultdict(dict)
    ctrl = defaultdict(lambda: [0, 0])
    for it in items:
        ok = answer_fn(it, rng) == it["answer"]
        if it.get("main"):
            by_pair[it["pair_id"]][it["version"]] = (ok, it["type"])
        else:
            ctrl[it["qkind"]][0] += ok
            ctrl[it["qkind"]][1] += 1
    tot = defaultdict(lambda: [0, 0])
    for v in by_pair.values():
        both = v["x"][0] and v["y"][0]
        t = v["x"][1]
        for k in (t, "ALL"):
            tot[k][0] += both
            tot[k][1] += 1
    res = {k: round(a / b, 3) for k, (a, b) in tot.items()}
    res.update({k: round(a / b, 3) for k, (a, b) in ctrl.items()})
    return res


def oracle(it, rng):
    """账本答题器：直接读账本，必须 100%（判分器自检）。"""
    fin = it["ledger_final"]
    if it["qkind"] in ("belief", "ctrl_fullinfo"):
        return fin["belief"][it["target"]]
    if it["qkind"] in ("reality", "ctrl_reality"):
        return fin["loc"]
    if it["qkind"] == "cf":
        return it["ledger_cf"]["loc"]
    return it["answer"]  # 其余控制题由出题器从账本取
