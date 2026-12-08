"""给 mlx-lm 的分词器包装加 enable_thinking=False 默认值，使训练的 prompt 边界与非思考评测的生成提示一致
（Qwen3.5 非思考生成提示以 `<think>\\n\\n</think>\\n\\n` 结尾）。mlx-lm 的 TokenizerWrapper 会把缺省的
enable_thinking 设成 True（`<think>\\n` 结尾），所以必须补在包装层。训练与评测脚本都先 import 本文件。"""
from mlx_lm import tokenizer_utils as _tu

_orig = _tu.TokenizerWrapper.apply_chat_template


def _patched(self, *a, **k):
    k.setdefault("enable_thinking", False)
    return _orig(self, *a, **k)


_tu.TokenizerWrapper.apply_chat_template = _patched
