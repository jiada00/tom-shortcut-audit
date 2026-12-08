"""overheard 回归（delfix P0-1）：暗中旁听者知道实情，但当事人不知道他在。
运行：uv run python scripts/delcheck/test_overheard.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from delcheck import belief, lie, relay, overheard, Ev
import narrgen2_ext as N2

INIT = "无"


def b(ev, path):
    return belief(INIT, [ev], path)[0]


# 1. 撒谎：甲骗乙说 v；丁暗中旁听。
ev = overheard(lie("t1", "甲", ["乙"], "V", sources=()), "丁")
assert b(ev, ["丁"]) == INIT          # 丁知道是谎：X 没变
assert b(ev, ["乙"]) == "V"           # 乙信了
assert b(ev, ["丁", "甲"]) == INIT    # 丁以为甲不信
assert b(ev, ["丁", "乙"]) == "V"     # 丁以为乙信了
# 关键：当事人不知道丁在——甲以为丁什么都没听见（skip：X 保持初值）；
# 旧写法下 甲→丁 落在实际点 L 上，会得出「甲以为丁知道谎」同样 INIT，所以用能区分的链：
# 甲以为丁以为乙：旧写法 甲→L, 丁→L(自环), 乙→h → V（甲以为丁以为乙信了）；新写法 甲→L, 丁→skip → INIT
assert b(ev, ["甲", "丁", "乙"]) == INIT, "甲不应以为丁在场"
assert b(ev, ["乙", "丁", "甲"]) == INIT   # 乙也不知道丁在

# 2. 转述：甲私下对丙说 V；丁暗中旁听。丁以为甲信 V（SP 点无 X，信念不变）
ev = overheard(relay("t2", "甲", ["丙"], "V"), "丁")
assert b(ev, ["丁", "丙"]) == "V"
assert b(ev, ["甲", "丁", "丙"]) == INIT, "甲不应以为丁在场"
assert b(ev, ["丙", "丁", "丙"]) == INIT, "丙不应以为丁在场"

# 3. 一次传名单 = 互知；分次调用 = 互不知对方在场（后加的躲得更深）
e2 = overheard(lie("t3", "甲", ["乙"], "V"), ["丁", "戊"])
assert b(e2, ["丁", "戊", "乙"]) == "V"   # 丁知道戊在，且以为乙信了
assert b(e2, ["戊", "丁", "乙"]) == "V"
assert b(e2, ["甲", "戊", "乙"]) == INIT
e1 = overheard(overheard(lie("t3", "甲", ["乙"], "V"), "丁"), "戊")
assert b(e1, ["戊", "丁", "乙"]) == "V"   # 戊（后到的）知道丁在
assert b(e1, ["丁", "戊", "乙"]) == INIT  # 丁不知道戊在
assert b(e1, ["甲", "丁", "乙"]) == INIT  # 当事人不知道任何人在

# 4. smear2 / reveal 的目击者同样不暴露给当事人
sm = N2.smear2("t4", "甲", ["乙"], ["丙"], "V", witnesses=["丁"])
assert b(sm, ["甲", "丁", "乙", "丙"]) == INIT, "smear2：说者不应以为丁在场"
assert b(sm, ["丁", "乙", "丙"]) == "V"
base = lie("t5", "甲", ["乙"], "V")
rv = N2.reveal("t5r", "丙", base, witnesses=["丁"])
assert b(rv, ["丙", "丁", "乙"]) == "V"       # 丙以为丁看到了实情，丁以为乙信
assert b(rv, ["丙", "甲", "丁", "乙"]) == INIT  # 丙以为甲不晓得丁在

print("test_overheard OK")
