#!/bin/bash
# 用法：sel_seed.sh <种子>：对该种子五组依次做调参集选步评测（让路包装（可省） 让路）并 select_s3
D=${TOMAUDIT_ROOT:-.}
M=${TOMAUDIT_ROOT:-.}
S=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s3
cd $D
for g in M C1 C0 N0 C2; do
  n=${g}_s$1
  [ -e $S/$n/SKIPPED ] && continue
  until [ -e $S/$n/DONE ]; do sleep 120; done
  [ -e $S/tune/$n/step5226.jsonl ] || bash $D/_build/lora/eval_ckpts.sh $S/$n $D/_build/lora/data/pool_tune.jsonl $S/tune/$n 800 1600 2400 3200 4000 4800 5226
  uv run --with numpy python $D/_build/lora/select_s3.py $n
done
