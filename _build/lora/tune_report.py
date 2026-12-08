"""调参集报告：各检查点的信念成对准确率与控制题准确率。用法：tune_report.py <items> <rows.jsonl>..."""
import sys
from collections import defaultdict
from stats import load, pair_table

items_path, *rows_paths = sys.argv[1:]
for rp in rows_paths:
    items, rows = load(items_path, rp)
    tab = pair_table(items, rows, "belief")
    acc = sum(t["ok"] for t in tab) / len(tab)
    c = defaultdict(list)
    for k, r in rows.items():
        q = items[k]["qkind"]
        if q.startswith("ctrl_"):
            c[q].append(r["correct"])
    cs = {q: round(sum(v) / len(v), 3) for q, v in sorted(c.items())}
    print(f"{rp.split('/')[-2]}/{rp.split('/')[-1]:16s} 信念成对 {acc:.3f} (n={len(tab)})  控制 {cs}")
