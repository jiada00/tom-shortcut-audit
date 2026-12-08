"""核 FANToM 冻结卷与官方原件逐题一致（maintainer 要求）。
官方原件：skywalker023/fantom task/dataset_loader.py 指定的
https://storage.googleapis.com/ai2-mosaic-public/projects/fantom/fantom.tar.gz
（sha256 1d08dfa0…53a4，与官方代码 expected_hash 一致）→ fantom_v1.json。
逐题核：set_id 存在、short_context 原文在题面里、问题原文一致、两选项 = {correct, wrong}、金标 = correct；二元题金标 = 官方 correct_answer 的 yes/no。
用法：python3 _build/evalpack/verify_fantom.py  → 期望「200 题 0 不一致」
"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import collections, json, os, re, sys
R = _os.path.join(_TA_CACHE, "evalpack")
o = json.load(open(f"{R}/raw/fantom_official/fantom_v1.json"))
by = collections.defaultdict(list)
for e in o:
    by[e["set_id"]].append(e)
fr = [json.loads(l) for l in open(f"{R}/frozen/fantom.jsonl")]
norm = lambda s: re.sub(r"\s+", " ", s).strip()
bad = []
for r in fr:
    txt = r["messages"][-1]["content"]
    sets = by.get(r["meta"]["set_id"])
    if not sets:
        bad.append((r["id"], "no_set")); continue
    if not any(norm(e["short_context"]) in norm(txt) for e in sets):
        bad.append((r["id"], "ctx"))
    q = txt.split("[Question]")[1]
    if r["scorer"] == "letter":
        qq, a, b = [norm(x) for x in re.search(r"\n(.*?)\nA\. (.*?)\nB\. (.*?)\n", q, re.S).groups()]
        hit = [x for e in sets for x in e["beliefQAs"] if norm(x["question"].split("\n")[0]) == qq or norm(x["question"]) == qq]
        if not hit:
            bad.append((r["id"], "q")); continue
        ca, wa = norm(hit[0]["correct_answer"]), norm(hit[0]["wrong_answer"])
        if {a, b} != {ca, wa}:
            bad.append((r["id"], "opts"))
        elif (a if r["gold"] == "A" else b) != ca:
            bad.append((r["id"], "gold"))
        if hit[0]["missed_info_accessibility"] != r["meta"]["access"]:
            bad.append((r["id"], "access"))
    else:
        key = "infoAccessibilityQAs_binary" if "-inf-" in r["id"] else "answerabilityQAs_binary"
        ql = norm(q.split("Your answer")[0])
        hit = [x for e in sets for x in e[key] if norm(x["question"]) in ql]
        if not hit:
            bad.append((r["id"], "q")); continue
        if norm(hit[0]["correct_answer"]).lower().split(":")[0].strip(" .") != r["gold"]:
            bad.append((r["id"], "gold"))
print(f"{len(fr)} 题 {len(bad)} 不一致", bad[:10])
sys.exit(1 if bad else 0)
