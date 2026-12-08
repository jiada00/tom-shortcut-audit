"""exp021 第二阶段：本地模型作答诊断题集（readme §六）。只在恢复闸门通过、预登记入库后跑；本机排队锁（可省）。

用法（关思考 / Base，选项字母 logit）：
  uv run --no-project --with mlx-lm --with "jinja2>=3.1.6" \
    python _build/fprint/run_model.py --model $TOMAUDIT_CACHE/models/Qwen3.5-4B --name q35-4b --mode logit
开思考（生成，温度 .6，按 Qwen 官方建议采样；截断或解析不出 = 格式错误）：
  … --mode think --max-tokens 4096 --budget-sec 28800
提示 = 前言 + 故事 + 问题 + 选项（A. B. …）+「答案：」。instruct 用 chat 模板；Base（路径含 -Base）用纯文本续写。
v2：每道诊断题三次呈现（选项循环移位，classify.expand，uid 后缀 #s<移位>）。开思考只跑 strategies.json 的 think_uids
（每格 16 道）。顺序：各格轮流、同题各呈现相邻，预算到点也能各格均匀。
logit 读法另记字母概率质量（K 个选项字母 + 带前导空格变体 在整个词表 softmax 里的总质量）；质量 < .5 记格式错误（analyze 里判）。
logit 读法照 _build/loadbear/run_model.py（只过最后一个位置的输出层，见 [internal note, unpublished]）。
断点续跑：按 uid 跳过已完成。输出 _build/fprint/out/<name>_<mode>.jsonl（不入库，只记 sha256）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import classify as C  # noqa: E402

LETTERS = "ABCDEFGHIJKL"   # 诊断题最多 11 个选项
SYSTEM = "你在读一个小故事并回答选择题。只回答一个选项字母。"
SEED = 20261203
SAMPLING = dict(temp=0.6, top_p=0.95, top_k=20)


def user_text(it):
    opts = "\n".join(f"{LETTERS[i]}. {o}" for i, o in enumerate(it["options"]))
    return f'{it["story"]}\n\n问题：{it["question"]}\n{opts}\n\n答案：'


def render(tok, base, it, think):
    u = user_text(it)
    if base:
        return SYSTEM + "\n\n" + u
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": u}]
    try:
        return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=think)
    except TypeError:
        return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


def parse(ans, K, opts=None):
    """答案段（</think> 之后）→ 选项序号；不唯一 / 找不到 = None（格式错误）。
    v2（评审① P1-4.3）：没有选项字母时，按选项文字做唯一包含匹配。"""
    t = unicodedata.normalize("NFKC", ans)
    t = re.sub(r"</?[A-Za-z_]+/?>", "", t)
    ok = LETTERS[:K]
    found = [x for x in re.findall(r"(?<![A-Za-z])([A-L])(?![A-Za-z])", t) if x in ok]
    if len(set(found)) == 1:
        return ok.index(found[0])
    m = re.findall(r"(?:答案|选)\s*[:：是为]?\s*([A-L])(?![A-Za-z])", t)
    if m and m[-1] in ok:
        return ok.index(m[-1])
    if opts:
        hit = [i for i, o in enumerate(opts) if o and o in t]
        hit = [i for i in hit if not any(j != i and opts[i] in opts[j] and opts[j] in t for j in hit)]
        if len(hit) == 1:
            return hit[0]
    return None


def last_logits(model, ids):
    import mlx.core as mx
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


def ordered(items, keep=None):
    """各格轮流取题；同一道题的各呈现相邻。keep = 只取这些 uid（开思考子集）。"""
    cells = defaultdict(list)
    for it in items:
        if keep is None or it["uid"] in keep:
            cells[it["key"]].append(it)
    out, i = [], 0
    while any(i < len(v) for v in cells.values()):
        for k in sorted(cells):
            if i < len(cells[k]):
                out += C.expand([cells[k][i]])
        i += 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--mode", choices=["logit", "think"], required=True)
    ap.add_argument("--set", default="set")
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--budget-sec", type=float, default=0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--force", action="store_true",
                    help="v2.2 预算强制：思考到 max_tokens 仍未收尾 → 接「\\n</think>\\n\\n」后按 logit 读字母（s1 budget forcing）")
    ap.add_argument("--fmt", choices=["auto", "chat", "plain"], default="auto",
                    help="提示格式。auto = 原设计（路径含 -Base 走纯文本续写，否则 chat 模板）；"
                         "chat / plain 强制（评审② P1-5 交叉格式：instruct 走 plain、Base 走 chat）")
    ap.add_argument("--adapter", default=None, help="exp030：LoRA 适配器目录（含 adapter_config.json + adapters.safetensors）；默认不挂")
    ap.add_argument("--setdir", default=None, help="exp030：题集目录（含 diag.jsonl、strategies.json）；默认 HERE/--set")
    ap.add_argument("--outdir", default=None, help="exp030：输出目录；默认 HERE/out")
    a = ap.parse_args()
    import mlx.core as mx
    from mlx_lm import load as mload
    from mlx_lm import stream_generate
    from mlx_lm.sample_utils import make_sampler
    base = "-Base" in a.model if a.fmt == "auto" else a.fmt == "plain"
    SET = Path(a.setdir).expanduser() if a.setdir else HERE / a.set
    meta = json.load(open(SET / "strategies.json"))
    keep = {u for m in meta.values() for u in m["think_uids"]} if a.mode == "think" else None
    items = ordered([json.loads(l) for l in open(SET / "diag.jsonl")], keep)
    if a.limit:
        items = items[: a.limit]
    out = (Path(a.outdir).expanduser() if a.outdir else HERE / "out") / f"{a.name}_{a.mode}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["uid"] for l in open(out)} if out.exists() else set()
    todo = [x for x in items if x["uid"] not in done]
    print(f"{a.name}/{a.mode}: total {len(items)} done {len(done)} todo {len(todo)} fmt={a.fmt} plain={base}", flush=True)
    model, tok = mload(str(Path(a.model).expanduser()), **({"adapter_path": str(Path(a.adapter).expanduser())} if a.adapter else {}))
    lid = []
    for L in LETTERS:
        t = tok.encode(L, add_special_tokens=False)
        assert len(t) == 1, (L, t)
        lid.append(t[0])
    sid = []   # 带前导空格的变体（「 A」若是单 token）
    for L in LETTERS:
        t = tok.encode(" " + L, add_special_tokens=False)
        sid.append(t[0] if len(t) == 1 and t[0] != lid[LETTERS.index(L)] else None)
    order = {it["uid"]: i for i, it in enumerate(sorted(items, key=lambda x: x["uid"]))}
    t0 = time.time()
    with open(out, "a") as f:
        for n, it in enumerate(todo):
            if a.budget_sec and time.time() - t0 > a.budget_sec:
                print("budget reached, exit clean", flush=True)
                break
            K = len(it["options"])
            gold = it["options"].index(it["gold"])
            ids = tok.encode(render(tok, base, it, a.mode == "think"), add_special_tokens=False)
            s = time.time()
            rec = dict(uid=it["uid"], base=it["base"], pres=it["pres"], order=it["order"], key=it["key"],
                       name=a.name, mode=a.mode,
                       n_tok=len(ids), K=K, gold=gold)
            if a.mode == "logit":
                lg = last_logits(model, ids)
                mx.eval(lg)
                lse = float(mx.logsumexp(lg).item())
                sc = [float(lg[lid[i]].item()) for i in range(K)]
                ids_all = [lid[i] for i in range(K)] + [sid[i] for i in range(K) if sid[i] is not None]
                mass = float(mx.exp(mx.logsumexp(lg[mx.array(ids_all)]) - lse).item())
                rec.update(scores=sc, letter_mass=round(mass, 4), pick=max(range(K), key=lambda i: sc[i]))
            else:
                mx.random.seed(SEED + order[it["uid"]])
                gen, ntok, fin, gids = "", 0, None, []
                for r in stream_generate(model, tok, prompt=ids, max_tokens=a.max_tokens,
                                         sampler=make_sampler(**SAMPLING)):
                    gen += r.text
                    gids.append(r.token)
                    ntok, fin = r.generation_tokens, r.finish_reason
                ans = gen.rpartition("</think>")[2] if "</think>" in gen else None
                trunc = fin == "length"
                pick = None if (trunc or ans is None) else parse(ans, K, it["options"])
                rec.update(gen_tokens=ntok, finish=fin, truncated=trunc, has_close_think=ans is not None,
                           answer_text=ans, pick=pick, raw=gen, sampling=SAMPLING, max_tokens=a.max_tokens,
                           forced=False)
                if a.force and trunc and "</think>" not in gen:
                    fids = ids + gids + tok.encode("\n</think>\n\n", add_special_tokens=False)
                    lg = last_logits(model, fids)
                    mx.eval(lg)
                    lse = float(mx.logsumexp(lg).item())
                    sc = [float(lg[lid[i]].item()) for i in range(K)]
                    ids_all = [lid[i] for i in range(K)] + [sid[i] for i in range(K) if sid[i] is not None]
                    mass = float(mx.exp(mx.logsumexp(lg[mx.array(ids_all)]) - lse).item())
                    rec.update(forced=True, scores=sc, letter_mass=round(mass, 4),
                               pick=max(range(K), key=lambda i: sc[i]))
            rec.update(correct=rec["pick"] == gold, seconds=round(time.time() - s, 2),
                       peak_gb=round(mx.get_peak_memory() / 1e9, 2))
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            if (n + 1) % 40 == 0:
                print(f"  {n + 1}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
    print("end", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
