"""delfix 第 3 步：用修好的语义对 exp015 v1/v2（dev+val）每道题重算金标。不覆盖任何原文件。

  cd <工作副本> && uv run python _build/delfix/recompute.py [--old]

输入：v1 = _build/narrgen/v1/{dev,val}.jsonl；v2 = 主工作区 _build/narrgen2/v2/{dev,val}.jsonl（只读）
输出：_build/delfix/{v1,v2}/{dev,val}.jsonl（修正版副本：A/B 的 gold/r/strong/prefix_ok/layers/supports/suffix_vals 按新语义重算，
      其余字段原样）+ recompute_stats.json + recompute_report.md
--old：先 patch 回旧语义，只做自检（重算金标应与原文件逐对一致），不写数据文件。
"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import argparse
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAIN = Path(_TA_ROOT)
sys.path.insert(0, str(ROOT / "scripts" / "delcheck"))
sys.path.insert(0, str(HERE))

ap = argparse.ArgumentParser()
ap.add_argument("--old", action="store_true")
a = ap.parse_args()
if a.old:
    import old_semantics
    old_semantics.patch()

sys.path.insert(0, str(ROOT / "_build" / "narrgen"))
import gen as G1  # noqa: E402  v1
import certify_del as C1  # noqa: E402
sys.path.insert(0, str(ROOT / "_build" / "narrgen2"))
import gen_v2 as G2  # noqa: E402
import certify_del_v2 as C2  # noqa: E402

SRC = {
    "v1": (G1, C1, {s: ROOT / "_build" / "narrgen" / "v1" / f"{s}.jsonl" for s in ("dev", "val")}),
    "v2": (G2, C2, {s: MAIN / "_build" / "narrgen2" / "v2" / f"{s}.jsonl" for s in ("dev", "val")}),
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def judge(it, X, res, G, C):
    """新语义下一个版本的认证问题清单（与 verify_item 的金标相关判据同口径，加乘积更新交叉核）。"""
    n = len(it["chain"])
    errs = []
    if res["r"] != n:
        errs.append("r≠n")
    if it["group"] == "strong" and not res["strong"]:
        errs.append("强判据不满足")
    if it["group"] == "prefix" and not (res["prefix_ok"] and res["gold"] in res["suffix_vals"]):
        errs.append("前缀组判据不满足")
    if res["gold"] in res["drop_vals"]:
        errs.append("跳层=金标")
    if res["gold"] not in X["options"]:
        errs.append("金标不在选项")
    try:
        c = C.certify_specs(X["specs"], it["chain"])
        if c["r"] != res["r"] or c["gold"] != res["gold"]:
            errs.append("乘积更新与 delcheck 不一致")
    except ValueError:
        errs.append("乘积更新信念不唯一")
    return errs


def main():
    out = {}
    detail = defaultdict(list)
    for ver, (G, C, files) in SRC.items():
        for split, path in files.items():
            items = [json.loads(l) for l in path.open()]
            new_items = []
            cell = defaultdict(lambda: dict(n=0, changed=0, cert_fail=0, ab_same=0, invalid=0, selfcheck_bad=0,
                                            changed_A=0, changed_B=0, changed_and_certfail=0))
            for it in items:
                key = f"{it['skel']}-{it['n']}"
                c = cell[key]
                c["n"] += 1
                new = json.loads(json.dumps(it))
                chg, fail = False, False
                for v in "AB":
                    X = it[v]
                    res = G.evaluate(X["specs"], it["chain"])
                    if a.old and (res["gold"] != X["gold"] or res["r"] != X["r"]):
                        c["selfcheck_bad"] += 1
                    if res["gold"] != X["gold"]:
                        chg = True
                        c["changed_" + v] += 1
                    errs = judge(it, X, res, G, C)
                    if errs:
                        fail = True
                    N = new[v]
                    N.update(gold=res["gold"], r=res["r"], strong=res["strong"], prefix_ok=res["prefix_ok"],
                             layers=[x for x, _ in res["pref"]], supports=res["sups"], suffix_vals=res["suffix_vals"])
                    N["delfix_errs"] = errs
                same = new["A"]["gold"] == new["B"]["gold"]
                c["changed"] += chg
                c["cert_fail"] += fail
                c["ab_same"] += same
                c["invalid"] += fail or same
                c["changed_and_certfail"] += chg and fail
                if chg or fail or same:
                    detail[f"{ver}-{split}"].append(dict(pair_id=it["pair_id"], cell=key, changed=chg, cert_fail=fail, ab_same=same,
                                                        old=[it["A"]["gold"], it["B"]["gold"]],
                                                        new=[new["A"]["gold"], new["B"]["gold"]],
                                                        errs=[new["A"]["delfix_errs"], new["B"]["delfix_errs"]]))
                new_items.append(new)
            out[f"{ver}-{split}"] = dict(cell)
            if not a.old:
                d = HERE / ver
                d.mkdir(exist_ok=True)
                with (d / f"{split}.jsonl").open("w") as f:
                    for it in new_items:
                        f.write(json.dumps(it, ensure_ascii=False) + "\n")
                out[f"{ver}-{split}-sha256"] = dict(src=sha(path), new=sha(d / f"{split}.jsonl"))
    # P0-2：v2 S10 里布置者混进搜出者的对（新生成规则下不会再出现）。
    # 同时按「布置者知道是假的、不据证物推断」读法（账本读法）重算：把布置者从 finders 去掉，看金标变化 / 认证失效 / A=B。
    p02 = []
    for split, path in SRC["v2"][2].items():
        for l in path.open():
            it = json.loads(l)
            if it["skel"] != "S10":
                continue
            rec = None
            alt = {}
            for v in "AB":
                sp = it[v]["specs"]
                plant = {s_["id"]: s_["kw"]["planter"] for s_ in sp if s_["ctor"] == "noop" and "planter" in s_["kw"]}
                n_sent = sum(1 for s_ in sp if s_["ctor"] == "discover" and plant.get(s_["ref"]) in s_["kw"]["finders"])
                if n_sent:
                    evs = G2.build_events(sp)
                    for k, s_ in enumerate(sp):   # 账本读法：布置者知道是假的，不据证物推断；仍以为同伴被骗
                        if s_["ctor"] == "discover" and plant.get(s_["ref"]) in s_["kw"]["finders"]:
                            pl, e = plant[s_["ref"]], evs[k]
                            e.edges["A"][pl] = "PL"
                            e.points["PL"] = {}
                            e.edges["PL"] = {pl: "PL", **{f: "R" for f in s_["kw"]["finders"] if f != pl}}
                    n_ = len(it["chain"])
                    res = G2.check("", G2.INIT, evs, it["chain"], show=False)
                    gold_ = res["pref"][n_][0]
                    sups = [x for _, x in res["pref"]]
                    drop = [G2.belief(G2.INIT, evs, it["chain"][:j] + it["chain"][j + 1:])[0] for j in range(1, n_ - 1)]
                    errs = []
                    if res["r"] != n_ or gold_ in drop:
                        errs.append("r≠n 或跳层=金标")
                    if it["group"] == "strong" and not res["strong"]:
                        errs.append("强判据不满足")
                    if it["group"] == "prefix" and not (res["prefix_ok"] and gold_ in [x for x, _ in res["suff"]]):
                        errs.append("前缀组判据不满足")
                    alt[v] = dict(gold=gold_, errs=errs, n_sent=n_sent)
            if alt:
                rec = dict(split=split, pair_id=it["pair_id"], cell=f"S10-{it['n']}", old=[it["A"]["gold"], it["B"]["gold"]],
                           alt_gold=[alt.get(v, {}).get("gold", it[v]["gold"]) for v in "AB"],
                           alt_errs={v: alt[v]["errs"] for v in alt}, n_sent=sum(x["n_sent"] for x in alt.values()))
                p02.append(rec)
    out["p02_planter_in_finders"] = p02
    tag = "old" if a.old else "new"
    (HERE / f"recompute_stats_{tag}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    (HERE / f"recompute_detail_{tag}.json").write_text(json.dumps(detail, ensure_ascii=False, indent=1))
    for k, v in out.items():
        if k.endswith("sha256") or k == "p02_planter_in_finders":
            continue
        tot = {x: sum(c[x] for c in v.values()) for x in next(iter(v.values()))}
        print(k, tot)
    cells = defaultdict(lambda: [0, 0, 0, 0])
    for r_ in p02:
        c = cells[r_["cell"]]
        c[0] += 1
        c[1] += r_["alt_gold"] != r_["old"]
        c[2] += any(r_["alt_errs"].values()) or r_["alt_gold"][0] == r_["alt_gold"][1]
        c[3] += r_["alt_gold"][0] == r_["alt_gold"][1]
    print("p02 planter∈finders 对数/金标变/认证失效/A=B（按格）:", dict(cells), "总", len(p02),
          "句次", sum(r_["n_sent"] for r_ in p02))


main()
