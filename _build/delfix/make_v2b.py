"""从 delfix/v2（P0-1 修正版金标）里再剔除 P0-2 违规对（S10 布置者∈搜出者，按新 well_defined 不合格），写 delfix/v2b/。
  uv run python _build/delfix/make_v2b.py"""
import json
from pathlib import Path
H = Path(__file__).resolve().parent
st = json.load(open(H / "recompute_stats_new.json"))
bad = {r["pair_id"] for r in st["p02_planter_in_finders"]}
(H / "v2b").mkdir(exist_ok=True)
tot = 0
for sp in ("dev", "val"):
    keep = [l for l in (H / "v2" / f"{sp}.jsonl").open() if json.loads(l)["pair_id"] not in bad]
    (H / "v2b" / f"{sp}.jsonl").write_text("".join(keep))
    tot += len(keep)
print("P0-2 违规对", len(bad), "→ v2b 保留", tot)
