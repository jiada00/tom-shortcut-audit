#!/bin/bash
# exp021 第二阶段排队 2：开思考（v2.2 预算强制，思考上限 1024，墙钟 12 h）。4B 后 9B。
cd "$(dirname "$0")/../.."
M=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models
RUN="uv run --no-project --with mlx-lm --with jinja2>=3.1.6 python _build/fprint"
step(){ echo "== $(date '+%F %T') start: $*"; "$@"; rc=$?; echo "== $(date "+%F %T") exit $rc: $*"; }
for x in "Qwen3.5-4B q35-4b" "Qwen3.5-9B q35-9b"; do
  set -- $x; step $RUN/run_model.py --model $M/$1 --name $2 --mode think --max-tokens 1024 --force --budget-sec 43200
done
