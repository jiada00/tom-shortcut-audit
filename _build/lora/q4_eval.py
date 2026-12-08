"""S4 的 Q4：用 evalpack 冻结卷（cmmlu 1000 / gsm8k 500）+ score.score 严格口径，本机 mlx 非思考贪心。
用法：q4_eval.py <b0|适配器目录> <cmmlu|gsm8k> <输出jsonl> [--limit N]
输出行：{key(=id), correct(严格；GSM8K 无「答案：」记错), lenient(GSM8K 宽松：末个数相等也算), strict_format, output}
评分口径只来自 evalpack/score.py（coordinating agent 目录，只读 import）；解码同 modalq4/local_eval.py（max_tokens 取自冻结行 gen 字段）。"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, _os.path.join(_TA_ROOT, "_build/evalpack"))
import mlx_patch  # noqa
import score as S
from mlx_lm import load, generate
from mlx_lm.sample_utils import make_sampler
args = [a for a in sys.argv[1:] if not a.startswith("--")]
lim = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
if lim is not None:
    args = [a for a in args if a != str(lim)]
name, src, out = args
M = _os.path.join(_TA_CACHE, "models/Qwen3.5-4B")
model, tk = load(M, adapter_path=None if name == "b0" else os.path.expanduser(name))
rows = [json.loads(l) for l in open(os.path.expanduser(f"$TOMAUDIT_CACHE/evalpack/frozen/{src}.jsonl"))][:lim]
t0 = time.time()
with open(out, "w") as f:
    for r in rows:
        p = tk.apply_chat_template(r["messages"], add_generation_prompt=True, tokenize=False)
        assert p.endswith("<think>\n\n</think>\n\n")
        o = generate(model, tk, prompt=p, max_tokens=r["gen"]["max_tokens"], sampler=make_sampler(temp=0.0), verbose=False)
        ok = bool(S.score(r["scorer"], r["gold"], o, r["meta"]))
        len_ok = ok
        if r["scorer"] == "gsm8k_num":
            v, _ = S.extract_number(o); g = S._to_dec(str(r["gold"])); len_ok = v is not None and g is not None and v == g
        f.write(json.dumps(dict(key=r["id"], correct=ok, lenient=bool(len_ok), strict_format=bool(S.strict_format(r["scorer"], o, r["meta"])), output=o), ensure_ascii=False) + "\n")
n = len(rows)
print(f"Q4 {src} n={n} secs={time.time()-t0:.0f} per_q={(time.time()-t0)/max(n,1):.2f}s out={out}")
