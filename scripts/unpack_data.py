#!/usr/bin/env python3
"""把 data/*.gz 还原到 data/MANIFEST.tsv 里写的路径，并逐个核对未压缩内容的 sha256。
用法：python3 scripts/unpack_data.py            # 在仓库根目录运行；只用标准库
      model-output logit 文件还原到 cache/ 下，之后请 export TOMAUDIT_CACHE=$PWD/cache"""
import gzip, hashlib, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
bad = ok = skipped = 0
for line in (root / "data/MANIFEST.tsv").read_text().splitlines()[1:]:
    rp, sha, nbytes, gz, note = line.split("\t")
    if not gz:
        skipped += 1
        print(f"跳过（无随附文件，按 note 重新生成）：{rp}")
        continue
    raw = gzip.decompress((root / "data" / gz).read_bytes())
    if hashlib.sha256(raw).hexdigest() != sha:
        bad += 1
        print(f"校验失败：{rp}")
        continue
    out = root / rp
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(raw)
    ok += 1
print(f"还原 {ok} 个，校验失败 {bad} 个，跳过 {skipped} 个")
sys.exit(1 if bad else 0)
