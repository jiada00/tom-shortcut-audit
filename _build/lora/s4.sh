#!/usr/bin/env bash
# S4 驱动：用法 s4.sh <条件_s种子> [集合...]   条件_s种子 如 B0_s0、M_s11（步号取自 s3/selected.json）
# 集合默认 val val2 disc act q4cmmlu q4gsm8k；act 只给 B0/M/C1。每项过 本机排队锁（可省）（外层请用 让路包装（可省） 包，好让训练让路）。
# 输出 ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s4/<条件_s种子>/<集>_<o|s>.jsonl（q4 只有 _o），已存在则跳过。
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; cd "$HERE"
N=$1; shift
S3=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s3; OUT=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s4/$N; mkdir -p $OUT
cond=${N%%_s*}
if [ "$cond" = B0 ]; then AD=""; else
  step=$(python3 -c "import json;print(json.load(open('$S3/selected.json'))['$N']['step'])"); [ "$step" != None ] || { echo "$N 无合格步，不进 S4"; exit 0; }
  t=$(mktemp -d); cp $S3/$N/adapter_config.json $t/
  f=$S3/$N/$(printf '%07d' $step)_adapters.safetensors; [ -e $f ] || f=$S3/$N/adapters.safetensors
  ln -s $f $t/adapters.safetensors; AD=$t; echo "$N step=$step"
fi
SETS=${*:-val val2 disc act q4cmmlu q4gsm8k}
Q1=$HERE/data/s4_val_q1.jsonl
[ -e $Q1 ] || python3 - <<P
import json
f=[l for l in open('$HERE/../0a-v4/val.jsonl') if (lambda r: r['type'] in ('see','early','tell','override','space_scope','time_clock') and r['shell']!='table' and r['qkind']=='belief')(json.loads(l))]
open('$Q1','w').writelines(f); print('s4_val_q1', len(f))
P
H="uv run --with mlx-lm==0.32.2 --with transformers --with jinja2"
MODEL=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/models/Qwen3.5-4B
for s in $SETS; do
  case $s in
    val) items=$Q1;; val2) items=data/val2.jsonl;; disc) items=data/val2_disc.jsonl;; act) items=data/valact.jsonl;;
    q4cmmlu|q4gsm8k) b=${s#q4}; o=$OUT/${s}_o.jsonl
      [ -e $o ] || $H python q4_eval.py ${AD:-b0} $b $o 2>&1 | grep -E "^Q4|Error"; continue;;
  esac
  [ $s = act ] && [ "$cond" != B0 ] && [ "$cond" != M ] && [ "$cond" != C1 ] && continue
  for ord in o s; do
    o=$OUT/${s}_$ord.jsonl; [ -e $o ] && continue
    sw=""; [ $ord = s ] && sw="--swap"
    $H python eval_run.py --model $MODEL ${AD:+--adapter $AD} --items $items --out $o $sw 2>&1 | grep -E "^EVAL|Error"
  done
done
[ -n "$AD" ] && rm -rf $AD
