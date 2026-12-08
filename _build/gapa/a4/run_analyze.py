"""A4：用主目录 _build/fprint/analyze.py（原样，不改）对 6 个条件（原 5 个 Qwen + g4-e4b）重判。
analyze.HERE 硬编码为脚本所在目录，这里只把它指向 _build/gapa/a4/view/（set、out/*.jsonl 均为软链），输出写 view/results.{json,md}。
用法：PYTHONDONTWRITEBYTECODE=1 uv run --no-project --with numpy python _build/gapa/a4/run_analyze.py
"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import sys
from pathlib import Path

F = Path(_os.path.join(_TA_ROOT, "_build/fprint"))
sys.path.insert(0, str(F))
import analyze  # noqa: E402

analyze.HERE = Path(__file__).resolve().parent / "view"
sys.argv = ["analyze.py"]
analyze.main()
