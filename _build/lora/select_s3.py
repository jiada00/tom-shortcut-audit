"""S3 选检查点：对 <组>_s<种子> 读调参集候选的评测输出，按 judge.select_ckpt（字面控制门，成对最高，并列取较早）选步。
用法：select_s3.py <组_s种子>...   结果写入 $TOMAUDIT_CACHE/exp014/s3/selected.json 并打印。"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, sys
from pathlib import Path
from collections import defaultdict
sys.path.insert(0, str(Path(__file__).parent))
from stats import load, pair_table
import judge
from common import DATA

S3 = Path(_TA_CACHE) / "exp014/s3"
out = S3 / "selected.json"
sel = json.loads(out.read_text()) if out.exists() else {}
for name in sys.argv[1:]:
    cands = []
    for step in judge.CAND_STEPS:
        f = S3 / "tune" / name / f"step{step}.jsonl"
        if not f.exists():
            continue
        items, rows = load(DATA / "pool_tune.jsonl", f)
        tab = pair_table(items, rows, "belief")
        c = defaultdict(list)
        for k, r in rows.items():
            q = items[k]["qkind"]
            if q.startswith("ctrl_"):
                c[q].append(r["correct"])
        m = lambda q: sum(c[q]) / len(c[q])
        cands.append(dict(step=step, pair=sum(t["ok"] for t in tab) / len(tab), real=m("ctrl_reality"), pres=m("ctrl_present"), full=m("ctrl_fullinfo")))
    pick = judge.select_ckpt(cands, name.split("_s")[0])
    sel[name] = dict(step=pick, cands=cands)
    print(name, "→", pick if pick else "无合格步（该种子记失败）")
    for c in cands:
        print("   ", c["step"], {k: round(v, 3) for k, v in c.items() if k != "step"})
out.write_text(json.dumps(sel, ensure_ascii=False, indent=1))
