#!/usr/bin/env python3
"""冒烟复现（不需要本地大模型，约 1 分钟，仅需 numpy）：
用 exp030 随附的模型作答文件重算「训练后指纹」的 36 个判定（9 格 × 4 个比较），
与实验记录 records/exp030-posttrain-fingerprint/report.md 第 2 节的表逐格比对。
用法：bash scripts/smoke.sh"""
import re, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]

def rows(path):
    out = {}
    for ln in Path(path).read_text().splitlines():
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if c and re.fullmatch(r"(il|lb|lk):\w+", c[0]):
            out.setdefault(c[0], c)   # 只取文件里第一张表
    return out

new = rows(root / "res/primary.md")
ref = rows(root / "records/exp030-posttrain-fingerprint/report.md")
# 重算表的判定列：[6]=M−B0，[8]=C1−B0，[9]=C0−B0，[10]=M−C0；报告表：[5],[6],[7],[8]
bad = 0
for cell in sorted(ref):
    a = [new[cell][i] for i in (6, 8, 9, 10)]
    b = [ref[cell][i] for i in (5, 6, 7, 8)]
    flag = "ok " if a == b else "BAD"
    bad += a != b
    print(flag, cell, a if a == b else (a, b))
print(f"共 {len(ref)} 格 × 4 个比较，不一致 {bad} 个")
sys.exit(1 if bad or len(ref) != 9 else 0)
