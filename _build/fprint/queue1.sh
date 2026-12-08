#!/bin/bash
# exp021 第二阶段排队 1：冒烟 + 五个 logit 条件。本机排队锁（可省）。
cd "$(dirname "$0")/../.."
M=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models
RUN="uv run --no-project --with mlx-lm --with jinja2>=3.1.6 python _build/fprint"
step(){ echo "== $(date '+%F %T') start: $*"; "$@"; rc=$?; echo "== $(date "+%F %T") exit $rc: $*"; }
step $RUN/smoke_base.py --model $M/Qwen3.5-4B-Base
step $RUN/run_model.py --model $M/Qwen3.5-4B --name smoke-q35-4b --mode think --limit 9
for x in "Qwen3.5-4B q35-4b" "Qwen3.5-9B q35-9b" "Qwen3-8B q3-8b" "Qwen3.5-4B-Base q35-4b-base" "Qwen3.5-9B-Base q35-9b-base"; do
  set -- $x; step $RUN/run_model.py --model $M/$1 --name $2 --mode logit
done
