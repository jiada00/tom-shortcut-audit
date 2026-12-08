#!/usr/bin/env bash
# exp030 全组冒烟：每组一个检查点（B0、M_s11、C1_s11、C0_s11）按正式评测完整跑一遍，写 exp030_smoke（不是 exp030）；只记有效输出率与正确率。每步单独过 heavy。
cd "$(dirname "$0")/../.."
for n in B0 M_s11 C1_s11 C0_s11; do
  [ -e ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp030_smoke/${n}_logit.jsonl ] && [ "$(wc -l < ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp030_smoke/${n}_logit.jsonl)" -ge 1620 ] && continue
  bash _build/exp030/run_one.sh $n ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp030_smoke
done
