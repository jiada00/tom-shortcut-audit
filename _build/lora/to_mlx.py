"""把 sft/<组>/{train,valid}.jsonl 转成 mlx-lm 的 chat 格式，并核对 mask 边界、截断。
用法：to_mlx.py <组> <输出目录> [--max-len 1024]"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import argparse, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import mlx_patch  # noqa
from mlx_lm.utils import load_tokenizer
from common import DATA, read_jsonl, write_jsonl, sha256_file

MODEL = _os.path.join(_TA_CACHE, "models/Qwen3.5-4B")


def conv(rows):
    return [{"messages": [{"role": "system", "content": r["system"]}, {"role": "user", "content": r["user"]},
                          {"role": "assistant", "content": r["assistant"]}]} for r in rows]


def check(tk, rows, max_len, n=None):
    ms = conv(rows)[:n] if n else conv(rows)
    over, lens, sup = 0, [], []
    for m in ms:
        full = tk.apply_chat_template(m["messages"])
        off = len(tk.apply_chat_template(m["messages"][:-1], add_generation_prompt=True))
        lens.append(len(full))
        sup.append(len(full) - off)
        ans = m["messages"][-1]["content"]
        tail = tk.decode(full[off:])
        assert tail.startswith(ans) and tail.rstrip("\n").endswith("<|im_end|>"), (tail[:80], ans[:40])
        assert tk.apply_chat_template(m["messages"][:-1], add_generation_prompt=True, tokenize=False).endswith("<think>\n\n</think>\n\n")
        assert full[:off] == tk.apply_chat_template(m["messages"][:-1], add_generation_prompt=True)
        over += len(full) > max_len
    return dict(n=len(ms), max_len=max(lens), over=over, sup_min=min(sup), sup_max=max(sup), sup_tail_example=repr(tail))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("group"); ap.add_argument("out"); ap.add_argument("--max-len", type=int, default=1024)
    a = ap.parse_args()
    tk = load_tokenizer(Path(MODEL))
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    for sp in ("train", "valid"):
        rows = read_jsonl(DATA / "sft" / a.group / f"{sp}.jsonl")
        print(sp, check(tk, rows, a.max_len))
        write_jsonl(out / f"{sp}.jsonl", conv(rows))
        print(out / f"{sp}.jsonl", sha256_file(out / f"{sp}.jsonl")[:12])
