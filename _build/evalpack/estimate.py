"""16 个模型（15 适配器 + B0）评完整套考卷的耗时估算。只估算，不载入模型。
uv run --with transformers --with "jinja2>=3.1.6" python _build/evalpack/estimate.py
速度参数是假设（标在 ASSUME 里），唯一实测是 exp009 冒烟的 4B 解码 ≈31 tok/s（mlx-lm 0.32.2，batch=1）。
"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, sys
from pathlib import Path

HERE = Path(__file__).parent
CACHE = Path(_TA_CACHE) / "evalpack"
TOK = Path(_TA_CACHE) / "models/Qwen3.5-4B"
N_MODELS = 16
# 假设的平均输出 token（含结束符）；GSM8K 允许几句推理，250 是猜的，上限 512
GEN_AVG = {"letter": 3, "yesno": 3, "open_exact": 8, "gsm8k_num": 250}
ASSUME = {
    "local": {"prefill_tok_s": 500, "decode_tok_s": 31, "per_req_s": 0.3, "per_model_load_s": 30,
              "note": "本机 mlx-lm batch=1；decode 来自 exp009 实测，prefill/开销为假设"},
    "cloud": {"prefill_tok_s": 15000, "decode_tok_s": 1500, "per_req_s": 0.0, "per_model_load_s": 90,
              "note": "单卡 A100/H100 级 + vLLM 连续批处理，4B；吞吐为假设；每个适配器含载入/热身 90s"},
}


def main():
    from transformers import AutoTokenizer
    tk = AutoTokenizer.from_pretrained(str(TOK))
    man = json.load(open(HERE / "manifest.json"))
    stats = {}
    for n, v in man["datasets"].items():
        rows = [json.loads(l) for l in open(CACHE / v["frozen_file"])]
        pt = [len(tk.apply_chat_template(r["messages"], tokenize=True, add_generation_prompt=True,
                                         enable_thinking=False, return_dict=True)["input_ids"]) for r in rows]
        g = sum(GEN_AVG[r["scorer"]] for r in rows)
        stats[n] = {"n": len(rows), "prompt_avg": sum(pt) / len(pt), "prompt_max": max(pt), "prompt_sum": sum(pt), "gen_sum": g}
    tot_n = sum(s["n"] for s in stats.values())
    tot_p = sum(s["prompt_sum"] for s in stats.values())
    tot_g = sum(s["gen_sum"] for s in stats.values())
    md = ["# 考卷体量与耗时估算（只估算，未载入模型）", "", "| 卷 | 题数 | 平均输入 token | 最长输入 | 假设平均输出 token |", "|---|---|---|---|---|"]
    for n, s in stats.items():
        md.append(f"| {n} | {s['n']} | {s['prompt_avg']:.0f} | {s['prompt_max']} | {s['gen_sum']/s['n']:.0f} |")
    md.append(f"| 合计 | {tot_n} | {tot_p/tot_n:.0f} | | {tot_g/tot_n:.0f} |")
    md += ["", "| 场景 | 每模型 | 16 个模型 | 假设 |", "|---|---|---|---|"]
    res = {}
    for k, a in ASSUME.items():
        per = tot_p / a["prefill_tok_s"] + tot_g / a["decode_tok_s"] + tot_n * a["per_req_s"] + a["per_model_load_s"]
        gsm = stats["gsm8k"]
        res[k] = per
        md.append(f"| {k} | {per/60:.0f} 分钟 | {per*N_MODELS/3600:.1f} 小时 | {a['note']} |")
    # 敏感度：GSM8K 输出若 400 而非 250
    alt = (stats["gsm8k"]["n"] * (400 - 250)) / ASSUME["local"]["decode_tok_s"] * N_MODELS / 3600
    md += ["", f"敏感度：GSM8K 平均输出若为 400 token（而非 250），本机总时长再加 {alt:.1f} 小时。"
           "本机重活被 lora 占满约 30 小时；本机评完 16 个模型需要排在 lora 之后。"]
    (HERE / "estimate.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
