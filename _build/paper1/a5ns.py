"""把 _build/gapa/a5/a5_stats.py 原样跑一遍，取它的命名空间（R、L、BASE、cells、item_acc …）和打印输出。
不改 a5_stats.py（它的哈希登记在 exp021 runs.md）；打印输出与 a5_stats.out 逐字相同才放行。"""
import contextlib
import io
import runpy
import sys

import common as C


def load(extra=()):
    buf = io.StringIO()
    argv = sys.argv
    sys.argv = ["a5_stats.py", *extra]
    try:
        with contextlib.redirect_stdout(buf):
            ns = runpy.run_path(str(C.GAPA / "a5/a5_stats.py"), run_name="__main__")
    finally:
        sys.argv = argv
    text = buf.getvalue()
    if not extra:
        ref = (C.GAPA / "a5/a5_stats.out").read_text()
        assert text == ref, "a5_stats 重跑输出与 a5_stats.out 不一致"
    return ns, text


def font():
    import matplotlib
    from matplotlib import font_manager as fm
    have = {f.name for f in fm.fontManager.ttflist}
    for n in ("PingFang SC", "Hiragino Sans GB", "Heiti SC", "Arial Unicode MS", "Noto Sans CJK SC"):
        if n in have:
            matplotlib.rcParams["font.sans-serif"] = [n]
            break
    matplotlib.rcParams["axes.unicode_minus"] = False


# 分类色（dataviz 默认调色板，固定顺序）；文本一律用文本色
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
INK, INK2, GRID = "#191919", "#666666", "#e5e5e5"
