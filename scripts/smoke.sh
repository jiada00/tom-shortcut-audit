#!/usr/bin/env bash
# 一条命令冒烟：还原数据 → 重算 exp030 → 与实验记录比对。不需要 GPU / 大模型 / API key。
set -euo pipefail
cd "$(dirname "$0")/.."
export TOMAUDIT_ROOT="$PWD" TOMAUDIT_CACHE="$PWD/cache"
python3 -I scripts/unpack_data.py
uv run --no-project --with numpy python _build/exp030/analyze030.py \
  --out "$TOMAUDIT_CACHE/exp030/out" --res res --what primary > /dev/null
python3 -I scripts/smoke_exp030.py
