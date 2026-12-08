"""exp019 第二阶段：本地模型选项打分（readme §五）。只在闸门通过后跑；本机排队锁（可省）。

用法：uv run --no-project --with mlx-lm --with "jinja2>=3.1.6" \
        python _build/loadbear/run_model.py --model $TOMAUDIT_CACHE/models/Qwen3.5-4B --name q35-4b --split dev [--limit N]
提示 = 前言 + 故事 + 问题 + 选项（A. B. …）+「答案：」。instruct 用 chat 模板、关思考；Base（路径含 -Base）用纯文本。
取提示末位置各选项字母 token 的 logit，取最大者；只过最后一个位置的输出层（见 [internal note, unpublished]）。
断点续跑：按 (pair_id, 版本) 跳过已完成。输出 out/model/<name>_<split>.jsonl。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_rules import load  # noqa: E402  只用核证通过的对

import mlx.core as mx  # noqa: E402

LETTERS = "ABCDEFGHIJ"
SYSTEM = "你在读一个小故事并回答选择题。只回答一个选项字母。"


def user_text(it):
    opts = "\n".join(f"{LETTERS[i]}. {o}" for i, o in enumerate(it["options"]))
    return f'{it["story"]}\n\n问题：{it["question"]}\n{opts}\n\n答案：'


def render(tok, base, it):
    u = user_text(it)
    if base:
        return SYSTEM + "\n\n" + u
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": u}]
    try:
        return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError:
        return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


def last_logits(model, ids):
    lm = model.language_model if hasattr(model, "language_model") else model
    inner = lm.model
    head = inner.embed_tokens.as_linear if getattr(lm.args, "tie_word_embeddings", False) else lm.lm_head
    from mlx_lm.models.base import create_attention_mask
    h = inner.embed_tokens(mx.array([ids]))
    fa = create_attention_mask(h, None)
    ssm = None
    if any(getattr(l, "is_linear", False) for l in inner.layers):
        from mlx_lm.models.base import create_ssm_mask
        ssm = create_ssm_mask(h, None)
    for layer in inner.layers:
        h = layer(h, mask=ssm if getattr(layer, "is_linear", False) else fa, cache=None)
    return head(inner.norm(h[:, -1:, :]))[0, 0].astype(mx.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    base = "-Base" in a.model
    pairs = load(a.split)
    items = [(r["pair_id"], v, f'{r["qtype"]}{r["k"]}', r[v]) for r in pairs for v in ("A", "B")]
    if a.limit:
        items = items[: a.limit]
    out = HERE / "out" / "model" / f"{a.name}_{a.split}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {(j["pair_id"], j["ver"]) for j in map(json.loads, open(out))} if out.exists() else set()
    todo = [x for x in items if (x[0], x[1]) not in done]
    print(f"{a.name} {a.split}: total {len(items)} done {len(done)} todo {len(todo)} base={base}", flush=True)
    from mlx_lm import load as mload
    model, tok = mload(a.model)
    lid = []
    for L in LETTERS:
        t = tok.encode(L, add_special_tokens=False)
        assert len(t) == 1, (L, t)
        lid.append(t[0])
    t0 = time.time()
    with open(out, "a") as f:
        for n, (pid, ver, cell, it) in enumerate(todo):
            ids = tok.encode(render(tok, base, it), add_special_tokens=False)
            lg = last_logits(model, ids)
            mx.eval(lg)
            no = len(it["options"])
            sc = [float(lg[lid[i]].item()) for i in range(no)]
            pick = max(range(no), key=lambda i: sc[i])
            gold = it["options"].index(it["gold"])
            f.write(json.dumps(dict(pair_id=pid, ver=ver, cell=cell, name=a.name, n_tok=len(ids), scores=sc,
                                    pick=pick, gold=gold, correct=pick == gold,
                                    peak_gb=round(mx.get_peak_memory() / 1e9, 2)), ensure_ascii=False) + "\n")
            f.flush()
            if (n + 1) % 25 == 0:
                print(f"  {n + 1}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
    print("done", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
