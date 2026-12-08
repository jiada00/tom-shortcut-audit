#!/usr/bin/env bash
# exp030：一个条件（B0 或 <组>_s<种子>）跑诊断题集（logit 读法）。步号取自 exp014 s3/selected.json（封存时选定，不重选）。
# 用法：bash _build/exp030/run_one.sh <B0|M_s11|…> <输出目录>   （输出目录：冒烟写 ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp030_smoke，正式写 ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp030/out）
# 自己不过 heavy；由调用方 `bash _build/exp030/run_one.sh …` 包（锁 fd 由 bash 继承）。
set -eu
N=$1; OUT=$2
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
MAIN=${TOMAUDIT_ROOT:-.}
S3=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s3
AD=""
if [ "$N" != B0 ]; then
  step=$(python3 -c "import json;print(json.load(open('$S3/selected.json'))['$N']['step'])")
  [ "$step" != None ] || { echo "$N 无合格步"; exit 3; }
  t=$(mktemp -d); cp $S3/$N/adapter_config.json $t/
  f=$S3/$N/$(printf '%07d' $step)_adapters.safetensors; [ -e $f ] || f=$S3/$N/adapters.safetensors
  ln -s $f $t/adapters.safetensors; AD=$t
  echo "$N step=$step ckpt=$f"; shasum -a 256 "$f"
fi
mkdir -p "$OUT"
uv run --no-project --with mlx-lm==0.32.2 --with transformers --with "jinja2>=3.1.6" --with numpy \
  python $ROOT/_build/fprint/run_model.py --model ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models/Qwen3.5-4B ${AD:+--adapter $AD} \
  --setdir $MAIN/_build/fprint/set --outdir "$OUT" --name "$N" --mode logit
[ -z "$AD" ] || rm -rf "$AD"
