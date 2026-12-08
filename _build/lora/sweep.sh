#!/usr/bin/env bash
# S1 lr 三点扫：M 组、种子 0、全量 5226 次微批（= 1306 次更新 = 对训练文件走一遍）。逐个本机排队锁（可省）。
set -u
cd "$(dirname "$0")"
OUT=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s1/sweep
mkdir -p $OUT
for lr in 1e-4 5e-5 2e-4; do
  d=$OUT/M_lr${lr}_s0
  [ -f $d/adapters.safetensors ] && [ -f $d/DONE ] && continue
  uv run --with mlx-lm==0.32.2 --with transformers --with jinja2 python train.py \
    --model ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models/Qwen3.5-4B --train --data ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/data/M --fine-tune-type lora \
    --num-layers 16 -c lora_cfg.yaml --iters 5226 --batch-size 2 --grad-accumulation-steps 4 --grad-checkpoint \
    --learning-rate $lr --mask-prompt --max-seq-length 1024 --adapter-path $d --steps-per-report 100 \
    --steps-per-eval 100000 --save-every 400 --seed 0 > $OUT/M_lr${lr}_s0.log 2>&1 && touch $d/DONE
done
