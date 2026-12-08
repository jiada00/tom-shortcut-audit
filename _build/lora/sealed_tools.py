"""封存工具：只输出世界级哈希清单（不输出任何题面）。
用法：python _build/lora/sealed_tools.py --world-hashes <封存目录> <输出文件>
读取目录里所有 *.jsonl（0a 格式封存集），每个世界输出一行 'W <世界哈希>'，每个家族一行 'F <家族哈希>'。
coordinating agent 代跑：封存内容不经过 lora 执行者。输出文件放到 _build/lora/sealed0a_world_hashes.txt。
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import file_world_hashes  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--world-hashes", required=True, metavar="DIR")
    ap.add_argument("out")
    a = ap.parse_args()
    ws, fs = set(), set()
    files = sorted(Path(a.world_hashes).expanduser().glob("*.jsonl"))
    if not files:
        raise SystemExit("目录里没有 *.jsonl")
    for f in files:
        w, fa = file_world_hashes(f)
        ws |= w
        fs |= fa
    Path(a.out).write_text("".join(f"W {h}\n" for h in sorted(ws)) + "".join(f"F {h}\n" for h in sorted(fs)))
    print(f"{len(files)} 个文件 → {len(ws)} 个世界哈希、{len(fs)} 个家族哈希 → {a.out}")


if __name__ == "__main__":
    main()
