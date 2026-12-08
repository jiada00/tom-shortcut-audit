"""S5 题集切分（coordinating agent 代跑；终端只打印份数与哈希，不打印任何题面）。
用法：python s5_prep.py <0a 封存目录（*.jsonl）> <sealed2.jsonl> <输出目录>
输出（写入 <输出目录>，建议 $TOMAUDIT_CACHE/exp014/s5/items，不入库）：
  s0a_q1.jsonl    0a 封存里 qkind=belief、type ∈ {see,early,tell,override,space_scope,time_clock}、shell≠table 的行（Q1，同 S4 过滤）
  s0a_main.jsonl  0a 封存里 qkind=belief、type=mislead、shell≠table 的行（Q2 主卷，同 S4 主卷口径：被留出机制 × 训练外壳）
  val2.jsonl / disc.jsonl / act.jsonl  sealed2 的 part=val2/disc/act（控制门、判别、QM）
"""
import hashlib, json, sys
from pathlib import Path
Q1T = ("see", "early", "tell", "override", "space_scope", "time_clock")
d0, s2, out = Path(sys.argv[1]).expanduser(), Path(sys.argv[2]).expanduser(), Path(sys.argv[3]).expanduser()
out.mkdir(parents=True, exist_ok=True)
rows0 = [json.loads(l) for f in sorted(d0.glob("*.jsonl")) for l in open(f) if l.strip()]
parts = {
    "s0a_q1": [r for r in rows0 if r["qkind"] == "belief" and r["type"] in Q1T and r["shell"] != "table"],
    "s0a_main": [r for r in rows0 if r["qkind"] == "belief" and r["type"] == "mislead" and r["shell"] != "table"],
}
rows2 = [json.loads(l) for l in open(s2) if l.strip()]
for p in ("val2", "disc", "act"):
    parts[p] = [r for r in rows2 if r.get("part") == p]
for name, rs in parts.items():
    f = out / f"{name}.jsonl"
    f.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rs))
    print(f"{name}: {len(rs)} 行 sha256={hashlib.sha256(f.read_bytes()).hexdigest()[:16]}")
