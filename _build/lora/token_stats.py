"""各组训练数据的 token 统计：输入 token、受监督输出 token（答案 + 结束符）、最长样本。只做分词，不载模型。
用法：uv run --with mlx-lm==0.32.2 python _build/lora/token_stats.py [数据目录] > 输出.json
"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, read_jsonl
from transformers import AutoTokenizer

MODEL = Path(_TA_CACHE) / "models/Qwen3.5-4B"
tok = AutoTokenizer.from_pretrained(str(MODEL))


def render(system, user):
    return tok.apply_chat_template([{"role": "system", "content": system}, {"role": "user", "content": user}],
                                   tokenize=False, add_generation_prompt=True, enable_thinking=False)


def stats(rows):
    pl, al = [], []
    for r in rows:
        p = tok(render(r["system"], r["user"]), add_special_tokens=False)["input_ids"]
        a = tok(r["assistant"] + "<|im_end|>", add_special_tokens=False)["input_ids"]
        pl.append(len(p)); al.append(len(a))
    n = len(rows)
    return {"n": n, "prompt_tok_total": sum(pl), "prompt_tok_mean": round(sum(pl) / n, 1), "prompt_tok_max": max(pl),
            "sup_tok_total": sum(al), "sup_tok_mean": round(sum(al) / n, 2), "sup_tok_max": max(al),
            "seq_max": max(a + b for a, b in zip(pl, al))}


d = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA
out = {}
for g in ("C0", "N0", "C1", "M", "C2"):
    out[g] = {"train": stats(read_jsonl(d / "sft" / g / "train.jsonl")), "valid": stats(read_jsonl(d / "sft" / g / "valid.jsonl"))}
print(json.dumps(out, ensure_ascii=False, indent=1))
