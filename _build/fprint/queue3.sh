#!/bin/bash
# exp021 排队 3：交叉提示格式 logit（评审② P1-5；maintainer 定「要做，排在 lora S3 之后」）。
# instruct 走纯文本续写（--fmt plain），Base 走 chat 模板（--fmt chat）；其余同 queue1 的 logit 条件。
# 用法（lora S3 释放锁后，由 coordinating agent 另行执行执行）：bash _build/fprint/queue3.sh > _build/fprint/out/queue3.log 2>&1
# 本机排队锁（可省）；跑完后重跑 analyze.py + report_tables.py，新条件自动并入。
cd "$(dirname "$0")/../.."
M=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models
RUN="uv run --no-project --with mlx-lm --with jinja2>=3.1.6 python _build/fprint"
step(){ echo "== $(date '+%F %T') start: $*"; "$@"; rc=$?; echo "== $(date "+%F %T") exit $rc: $*"; }
for x in "Qwen3.5-4B q35-4b-plain plain" "Qwen3.5-9B q35-9b-plain plain" "Qwen3-8B q3-8b-plain plain" \
         "Qwen3.5-4B-Base q35-4b-base-chat chat" "Qwen3.5-9B-Base q35-9b-base-chat chat"; do
  set -- $x; step $RUN/run_model.py --model $M/$1 --name $2 --mode logit --fmt $3
done
