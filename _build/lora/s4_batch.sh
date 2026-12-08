#!/usr/bin/env bash
# 用法：s4_batch.sh <名>...  依次跑 s4.sh（外层 让路包装（可省） 包住）；日志 s4/<名>.log
HERE="$(cd "$(dirname "$0")" && pwd)"; M=${TOMAUDIT_ROOT:-.}
mkdir -p ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s4
for n in "$@"; do bash $HERE/s4.sh $n > ${TOMAUDIT_CACHE:-$HOME/.cache/tomaudit}/exp014/s4/$n.log 2>&1; done
