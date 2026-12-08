#!/usr/bin/env bash
# USER_R 副口径：s4r.sh <条件_s种子>（C1/C2）在 val2 的 belief 行（2400）原/换序各跑一遍，输出 s4/<名>/valR_<o|s>.jsonl
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; cd "$HERE"
N=$1; S3=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s3; OUT=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s4/$N; mkdir -p $OUT
step=$(python3 -c "import json;print(json.load(open('$S3/selected.json'))['$N']['step'])"); [ "$step" != None ] || { echo "$N 无合格步"; exit 0; }
t=$(mktemp -d); cp $S3/$N/adapter_config.json $t/
f=$S3/$N/$(printf '%07d' $step)_adapters.safetensors; [ -e $f ] || f=$S3/$N/adapters.safetensors
ln -s $f $t/adapters.safetensors
H="uv run --with mlx-lm==0.32.2 --with transformers --with jinja2"
for ord in o s; do
  o=$OUT/valR_$ord.jsonl; [ -e $o ] && continue
  sw=""; [ $ord = s ] && sw="--swap"
  $H python eval_run.py --model ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models/Qwen3.5-4B --adapter $t --items data/s4_val2_belief.jsonl --out $o --prompt R $sw 2>&1 | grep -E "^EVAL|Error"
done
rm -rf $t
