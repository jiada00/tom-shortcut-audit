"""exp014 评测：非思考、贪心。D = 只出字母（取首个 token 的全词表 argmax，等价于贪心生成的第一个 token）；
R = 推理提示，贪心生成至「答案：X」；F = 填空，贪心生成≤16 token。
用法：eval_run.py --model M [--adapter A] --items X.jsonl --out O.jsonl [--prompt D|R|F] [--swap]
输出每题一行：key / pred / gold_letter / correct / margin（A−B logit 差，D 口径）。
--swap：把两个选项倒序呈现（重排卷），按答案实体计分。"""
import argparse, json, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import mlx_patch  # noqa
import mlx.core as mx
from mlx_lm import load, generate
from build_sets import USER_D, USER_R, USER_F
from common import SYSTEM, read_jsonl, sha256_file


def prompt_text(tk, it, kind, swap):
    opts = list(it["options"])
    if swap:
        opts = opts[::-1]
    tpl = {"D": USER_D, "R": USER_R}.get(kind, USER_F)
    if kind == "F":
        user = tpl.format(story=it["story"], question=it["question"] + "只回答容器的名称。")
    else:
        user = tpl.format(story=it["story"], question=it["question"], o0=opts[0], o1=opts[1])
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
    return tk.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False), opts


def key_of(it):
    return f"{it['shell']}|{it['pair_id']}|{it['version']}|{it['qkind']}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--adapter")
    ap.add_argument("--items", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--prompt", default="D"); ap.add_argument("--swap", action="store_true")
    ap.add_argument("--batch", type=int, default=8); ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    model, tk = load(os.path.expanduser(a.model), adapter_path=os.path.expanduser(a.adapter) if a.adapter else None)
    items = read_jsonl(a.items)[: a.limit]
    lm = model.language_model
    idA, idB = tk.encode("A")[0], tk.encode("B")[0]
    rows, t0 = [], time.time()
    texts = [prompt_text(tk, it, a.prompt, a.swap) for it in items]
    if a.prompt == "D":
        order = sorted(range(len(items)), key=lambda i: len(texts[i][0]))
        res = {}
        for s in range(0, len(order), a.batch):
            idx = order[s: s + a.batch]
            toks = [tk.encode(texts[i][0]) for i in idx]
            L = max(map(len, toks))
            x = mx.array([t + [0] * (L - len(t)) for t in toks])
            h = lm.model(x)
            last = mx.stack([h[b, len(toks[b]) - 1] for b in range(len(idx))])
            lg = lm.model.embed_tokens.as_linear(last) if lm.args.tie_word_embeddings else lm.lm_head(last)
            top = mx.argmax(lg, axis=-1).tolist()
            ab = (lg[:, idA] - lg[:, idB]).tolist()
            mx.eval(lg)
            for b, i in enumerate(idx):
                res[i] = (tk.decode([top[b]]).strip(), ab[b])
        for i, it in enumerate(items):
            opts = texts[i][1]
            pred, m = res[i]
            gl = "AB"[opts.index(it["answer"])]
            rows.append(dict(key=key_of(it), pred=pred, gold=gl, correct=pred == gl, margin=m, swap=a.swap))
    else:
        for i, it in enumerate(items):
            opts = texts[i][1]
            out = generate(model, tk, prompt=texts[i][0], max_tokens=200 if a.prompt == "R" else 16, verbose=False)
            if a.prompt == "R":
                pred = out.strip()[-1:] if "答案：" in out else ""
                if "答案：" in out:
                    pred = out.split("答案：")[-1].strip()[:1]
                gl = "AB"[opts.index(it["answer"])]
            else:
                pred, gl = out.strip(), it["answer"]
            rows.append(dict(key=key_of(it), pred=pred, gold=gl, correct=pred == gl, out=out if a.prompt == "R" else None, swap=a.swap))
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    acc = sum(r["correct"] for r in rows) / len(rows)
    print(f"EVAL n={len(rows)} acc={acc:.4f} secs={time.time()-t0:.0f} peak_gb={mx.get_peak_memory()/1e9:.2f} out={a.out} sha={sha256_file(a.out)[:12]}")


main()
