"""A4：exp021 logit 读法跑非 Qwen 模型（Gemma 4 等）。原样调用 _build/fprint/run_model.py 的 main()，
只把 last_logits 换成「整段前向、取最后一个位置」的通用版本。

为什么要换：fprint 的 last_logits 手工逐层前向（只为省显存，见 [internal note, unpublished]），
依赖 Qwen/Llama 式的 embed→layers→norm→lm_head；Gemma 4 有逐层输入（per-layer embeddings）、KV 共享、
末层 logit softcap，手工路径会算错。整段前向数学上等价于原读法（同一提示、同一最后位置的完整 logits）。
softcap 是单调变换，不改 argmax，但会改字母概率质量（letter_mass），这一点在 runs.md 记明。

用法（与 run_model.py 参数相同，加 --out-dir 指到 _build/gapa/a4/out）：
  uv run --no-project --with mlx-lm --with "jinja2>=3.1.6" \
    python _build/gapa/a4/run_model_any.py --model $TOMAUDIT_CACHE/models/gemma-4-E4B-it --name g4-e4b --mode logit \
    --set $TOMAUDIT_ROOT/_build/fprint/set
等价性核对：--model …/Qwen3.5-4B --name eqcheck-q35-4b --mode logit --limit 30，与 fprint 输出逐条比 scores。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FP = HERE.parents[1] / "fprint"
sys.path.insert(0, str(FP))
import run_model as RM  # noqa: E402


def last_logits_full(model, ids):
    import mlx.core as mx
    out = model(mx.array([ids]))
    return out[0, -1].astype(mx.float32)


RM.last_logits = last_logits_full
RM.HERE = HERE   # 输出写到 _build/gapa/a4/out/；题集用 --set 传主目录 fprint/set 的绝对路径（pathlib 遇绝对路径取后者）

if __name__ == "__main__":
    RM.main()
