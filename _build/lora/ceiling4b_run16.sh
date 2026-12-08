#!/usr/bin/env bash
# ceiling4b 16k 缩量版（12-08）：50 题（每格 5 对两版），上限 16000，m_s11 先（复用旧 32k 结果）再基座，本机排队锁（可省），断点续跑。
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; cd "$HERE/../.."
S3=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s3; OUT=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/ceiling4b
step=$(python3 -c "import json;print(json.load(open('$S3/selected.json'))['M_s11']['step'])")
t=$(mktemp -d); cp $S3/M_s11/adapter_config.json $t/
f=$S3/M_s11/$(printf '%07d' $step)_adapters.safetensors; [ -e $f ] || f=$S3/M_s11/adapters.safetensors
ln -s $f $t/adapters.safetensors
H="uv run --with mlx-lm==0.32.2 --with transformers --with jinja2 python _build/lora/ceiling4b_cap.py"
echo "m_s11 step=$step $(date)"
$H m_s11_16k $t $OUT --sub50
echo "base $(date)"
$H b0_16k b0 $OUT --sub50
rm -rf "$t"
echo "done $(date)"
