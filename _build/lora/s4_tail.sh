#!/usr/bin/env bash
# 接在 s4_batch 之后：C1_s13、C0_s13（等选步结果）。USER_R 副口径（s4r.sh）12-06 挂起，不在自动队列，脚本留备用
HERE="$(cd "$(dirname "$0")" && pwd)"; M=${TOMAUDIT_ROOT:-.}
S4=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s4; S3=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s3
while pgrep -f "s4_batch.sh B0_s0" >/dev/null; do sleep 120; done
for n in C1_s13 C0_s13; do
  until python3 -c "import json,sys;sys.exit(0 if '$n' in json.load(open('$S3/selected.json')) else 1)"; do sleep 120; done
  bash $HERE/s4.sh $n > $S4/$n.log 2>&1
done
