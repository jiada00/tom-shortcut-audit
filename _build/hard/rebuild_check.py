"""exp005 版：开关关着时旧题集逐字节重建一致的证明（只读主目录里的旧题集，产出写 scratch）。
用法：uv run --no-project python _build/ladder/rebuild_check.py <scratch 目录>
(1) 0a-v4 dev：按主目录 audit.json 的 n/seed0，用当前引擎重建 dev.jsonl，比 sha256
(2) h0flag v3：照 make_items_v3.py 的流程（开 WATCH_V3）在 scratch 重生，比 items_core630_v3.jsonl 的 sha256
"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import hashlib, json, shutil, subprocess, sys
from pathlib import Path
SCR = Path(sys.argv[1]); SCR.mkdir(parents=True, exist_ok=True)
ROOT = Path(__file__).resolve().parents[2]
MAIN = Path(_os.path.join(_TA_ROOT, "_build"))
sys.path.insert(0, str(ROOT / "engine"))
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
res = {}
# (1) 0a-v4 dev
from slab_engine.release import make_split
aud = json.load(open(MAIN / "0a-v4/audit.json"))
n, seed0 = aud["n"], aud["seed0"]
n_dev = n["dev"] if isinstance(n, dict) else n
dev = make_split("dev", n_dev, seed0)
out = SCR / "dev.jsonl"
with open(out, "w") as f:
    for r in dev: f.write(json.dumps(r, ensure_ascii=False) + "\n")
res["0a-v4 dev"] = dict(n=n, seed0=seed0, rebuilt=sha(out), main_file=sha(MAIN / "0a-v4/dev.jsonl"), audit=aud["files_sha256"]["dev.jsonl"])
# 本单（exp005）只新增 hard.py。基线 = 开工前 main 的引擎（92eface）重建的同一份 dev：必须与当前引擎逐字节相同
base_dir = SCR / "eng_base"; shutil.rmtree(base_dir, ignore_errors=True); base_dir.mkdir()
subprocess.run(f"git archive 92eface engine/slab_engine | tar -x -C {base_dir}", shell=True, check=True, cwd=ROOT)
code = ("import sys,json,hashlib;sys.path.insert(0,'.');from slab_engine.release import make_split;"
        f"d=make_split('dev',{n_dev},{seed0});print(hashlib.sha256(''.join(json.dumps(r,ensure_ascii=False)+chr(10) for r in d).encode()).hexdigest())")
res["0a-v4 dev"]["base_engine_92eface"] = subprocess.run([sys.executable, "-c", code], cwd=base_dir / "engine", capture_output=True, text=True).stdout.strip()
res["0a-v4 dev"]["same"] = res["0a-v4 dev"]["rebuilt"] == res["0a-v4 dev"]["base_engine_92eface"]
# 已知：main 引擎本身（fc2df80，h0flag 的 space_scope 配平）与 0a-v4 入库时的 dev 不同，只差 space_scope 题面（400 条），非本单改动
a = [json.loads(l) for l in open(out)]; b = [json.loads(l) for l in open(MAIN / "0a-v4/dev.jsonl")]
res["0a-v4 dev"]["vs_recorded_0a-v4_differs_only_in"] = sorted({f"{x['type']}/{x['version']}" for x, y in zip(a, b) if x != y})
res["0a-v4 dev"]["vs_recorded_n_diff"] = sum(x != y for x, y in zip(a, b))
# (2) h0flag v3
h = SCR / "h0"; h.mkdir(exist_ok=True)
for f in ("items_core630_v2.jsonl",): shutil.copy(MAIN / "h0flag-v1" / f, h / f)
src = (MAIN / "h0flag-v1/make_items_v3.py").read_text().replace("ROOT = Path(__file__).resolve().parents[2]", f"ROOT = Path({str(ROOT)!r})")
(h / "make_items_v3.py").write_text(src)
subprocess.run([sys.executable, str(h / "make_items_v3.py")], check=True, capture_output=True, cwd=ROOT)
res["h0flag v3"] = dict(rebuilt=sha(h / "items_core630_v3.jsonl"), main_file=sha(MAIN / "h0flag-v1/items_core630_v3.jsonl"))
res["h0flag v3"]["same"] = res["h0flag v3"]["rebuilt"] == res["h0flag v3"]["main_file"]
# (3) exp004 items（ladder.py 生成）：用 ladder/make_items.py 的逻辑在 scratch 重生，比入库的 items.jsonl
from slab_engine import ladder as LD
items = LD.generate(15)
cell_i = {}
for it in items:
    if it["qkind"] == "ctrl_reality":
        k = cell_i.get(it["type"], 0); cell_i[it["type"]] = k + 1; it["run_opus"] = k < 2
    else: it["run_opus"] = True
for p in LD.make_probes(): p["run_opus"] = True; items.append(p)
o4 = SCR / "ladder_items.jsonl"; o4.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items))
res["exp004 items"] = dict(rebuilt=sha(o4), repo_file=sha(ROOT / "_build/ladder/items.jsonl"))
res["exp004 items"]["same"] = res["exp004 items"]["rebuilt"] == res["exp004 items"]["repo_file"]
print(json.dumps(res, ensure_ascii=False, indent=1))
sys.exit(0 if all(v["same"] for v in res.values()) else 1)
