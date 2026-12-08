#!/usr/bin/env bash
# S5 一条命令（coordinating agent 代跑一次）：切题集 → 9 个模型逐个评测 → judge 汇总（只打印聚合数字）。
# 用法（不要外套 本机排队锁（可省）：s5.sh 内每次 eval 已本机排队锁（可省），外套会让内层 lockf 等外层释放同一把锁而死锁）：
#   bash _build/lora/s5_run.sh <0a 封存目录> <sealed2.jsonl> [输出根目录=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s5] [LIMIT]
# 模型：B0_s0 M_s11 M_s12 M_s13 C1_s11 C1_s12 C1_s13 C0_s11 C0_s12（N0、C2、C0_s13 不评）。已有输出自动跳过，可断点续跑。
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
SEAL0A=$1; SEAL2=$2; ROOT=${3:-${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s5}; LIM=${4:-}
mkdir -p $ROOT; IT=$ROOT/items
[ -e $IT/val2.jsonl ] || python3 $HERE/s5_prep.py $SEAL0A $SEAL2 $IT
for n in ${S5_MODELS:-B0_s0 M_s11 M_s12 M_s13 C1_s11 C1_s12 C1_s13 C0_s11 C0_s12}; do
  bash $HERE/s5.sh $n $IT $ROOT $LIM
done
uv run --with numpy python $HERE/judge.py --root $ROOT --s5-items $IT --out $ROOT/judge_s5.json
python3 - <<P
import json
R=json.load(open("$ROOT/judge_s5.json"))
for k in ("unexplainable","main_group","q1","q2","q2_parts","control","holm_p","qm_raw","template"):
    print(k, json.dumps(R.get(k), ensure_ascii=False, default=str)[:1500])
P
