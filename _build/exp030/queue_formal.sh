#!/usr/bin/env bash
# exp030 正式运行：9 个条件，每个单独过 heavy，写 ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp030/out（冻结提交 5299ad6 之后）。
cd "$(dirname "$0")/../.."
mkdir -p ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp030/out
for n in B0 M_s11 M_s12 M_s13 C1_s11 C1_s12 C1_s13 C0_s11 C0_s12; do
  f=${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp030/out/${n}_logit.jsonl
  [ -e "$f" ] && [ "$(wc -l < "$f")" -ge 1620 ] && continue
  bash _build/exp030/run_one.sh $n ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp030/out
done
echo formal-done
