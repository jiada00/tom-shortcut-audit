"""mlx-lm LoRA 训练入口：先打补丁（非思考模板边界）再转调 mlx_lm.lora。参数照 mlx_lm.lora 的命令行。
结束时打印 Metal 峰值内存（GB），供 runs.md 记录。"""
import atexit
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import mlx_patch  # noqa
import mlx.core as mx
from mlx_lm.lora import main

atexit.register(lambda: print(f"PEAK_METAL_GB {mx.get_peak_memory() / 1e9:.2f}", flush=True))
main()
