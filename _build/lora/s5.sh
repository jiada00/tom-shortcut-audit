#!/usr/bin/env bash
# S5 单模型评测：s5.sh <条件_s种子> <题集目录> <输出根目录> [LIMIT]   B0 用 B0_s0；步号取自 s3/selected.json
# 集合：val（0a 封存 Q1）、m0a（0a 封存 mislead 主卷）、val2/disc/act（sealed2）；act 只给 B0/M/C1；原/换序各跑；已有则跳过。
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; cd "$HERE"
N=$1; IT=$2; ROOT=$3; LIM=${4:-}
S3=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s3; OUT=$ROOT/$N; mkdir -p $OUT
cond=${N%%_s*}
if [ "$cond" = B0 ]; then AD=""; else
  step=$(python3 -c "import json;print(json.load(open('$S3/selected.json'))['$N']['step'])"); [ "$step" != None ] || { echo "$N 无合格步，不评"; exit 0; }
  t=$(mktemp -d); cp $S3/$N/adapter_config.json $t/
  f=$S3/$N/$(printf '%07d' $step)_adapters.safetensors; [ -e $f ] || f=$S3/$N/adapters.safetensors
  ln -s $f $t/adapters.safetensors; AD=$t; echo "$N step=$step"
fi
H="uv run --with mlx-lm==0.32.2 --with transformers --with jinja2"
for s in val m0a val2 disc act; do
  case $s in val) f=s0a_q1;; m0a) f=s0a_main;; *) f=$s;; esac
  if [ $s = act ] && [ "$cond" != B0 ] && [ "$cond" != M ] && [ "$cond" != C1 ]; then continue; fi
  for ord in o s; do
    o=$OUT/${s}_$ord.jsonl; if [ -e $o ]; then continue; fi
    sw=""; [ $ord = s ] && sw="--swap"
    $H python eval_run.py --model ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models/Qwen3.5-4B ${AD:+--adapter $AD} --items $IT/$f.jsonl --out $o $sw ${LIM:+--limit $LIM} 2>&1 | grep -E "^EVAL|Error"
  done
done
if [ -n "$AD" ]; then rm -rf $AD; fi
