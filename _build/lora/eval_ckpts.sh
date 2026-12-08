#!/usr/bin/env bash
# 用法：eval_ckpts.sh <适配器目录> <题集> <输出目录> <步1> <步2> ...  各检查点（微批步号）评一遍；B0 另评请直接 eval_run.py。
set -u
cd "$(dirname "$0")"
AD=$1; ITEMS=$2; OUT=$3; shift 3
mkdir -p $OUT
for s in "$@"; do
  t=$(mktemp -d); cp $AD/adapter_config.json $t/; f=$AD/$(printf '%07d' $s)_adapters.safetensors; [ -e $f ] || f=$AD/adapters.safetensors  # 末点 5226 只存为 adapters.safetensors
  ln -s $f $t/adapters.safetensors
  uv run --with mlx-lm==0.32.2 --with transformers --with jinja2 python eval_run.py \
    --model ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models/Qwen3.5-4B --adapter $t --items $ITEMS --out $OUT/step$s.jsonl 2>&1 | grep EVAL
  rm -rf $t
done
