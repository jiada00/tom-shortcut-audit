#!/usr/bin/env bash
# A4 等价性核对 + Gemma 4 正式跑（同一把重活锁里顺序跑）
set -x
cd ${TOMAUDIT_ROOT:-.}
R="uv run --no-project --with mlx-lm==0.32.2 --with jinja2>=3.1.6 python _build/gapa/a4/run_model_any.py --set ${TOMAUDIT_ROOT:-.}/_build/fprint/set --mode logit"
/usr/bin/time -l $R --model ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models/Qwen3.5-4B --name eqcheck-q35-4b --limit 30 > _build/gapa/a4/out/eqcheck.log 2>&1; echo "eq exit $?"
# Gemma 4 E4B-it 正式 logit（1620 条；--budget-sec 1700 保证单条命令 < 30 分钟，未完成可同命令续跑）
/usr/bin/time -l $R --model ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models/gemma-4-E4B-it --name g4-e4b --budget-sec 1700 > _build/gapa/a4/out/g4-e4b.log 2>&1; echo "g4 exit $?"
