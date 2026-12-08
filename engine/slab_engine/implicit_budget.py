"""exp006 预算守卫：调用前预留、按组结算、断点续跑、超时预留继续占额。纯 Python，线程安全，账落盘（jsonl）。
committed = 已结算实际花费 + 未结算的开放预留 + 限位预留（超时/崩溃后无法确认是否已计费的单次调用上界）。
一组 = 完整匹配组（T1：一对 x/y × 隐含/明写）、T2 六调用组（x/y × 三问）或单个控制题。
"""
from __future__ import annotations

import json
import threading
from pathlib import Path


class BudgetError(RuntimeError):
    pass


class Budget:
    def __init__(self, stop, path=None):
        self.stop = float(stop)
        self.path = Path(path) if path else None
        self.lock = threading.Lock()
        self.spent, self.limbo, self.open = 0.0, 0.0, {}
        if self.path and self.path.exists():
            self._load()

    def _log(self, **r):
        if self.path:
            with open(self.path, "a") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    def _load(self):
        for line in open(self.path):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r["op"] == "reserve":
                self.open[r["gid"]] = r["amount"]
            elif r["op"] == "settle":
                self.open.pop(r["gid"], None)
                self.spent += r["actual"]
                self.limbo += r.get("limbo", 0.0)
            elif r["op"] == "release_limbo":
                self.limbo = max(0.0, self.limbo - r["amount"])

    def committed(self):
        return self.spent + self.limbo + sum(self.open.values())

    def try_reserve(self, gid, amount, need_after=0.0):
        """预留一整组费用。need_after = 该组所依赖、尚未跑完的控制格还需要的预留（只够主问不够控制 → 拒开）。"""
        with self.lock:
            if gid in self.open:
                return True
            if self.committed() + amount + need_after > self.stop + 1e-12:
                return False
            self.open[gid] = amount
            self._log(op="reserve", gid=gid, amount=amount)
            return True

    def settle(self, gid, actual, limbo=0.0):
        """一组结束（或崩溃后恢复）：释放预留，记实际花费；limbo = 超时未结算调用的单次上界之和，继续占额。"""
        with self.lock:
            self.open.pop(gid, None)
            self.spent += actual
            self.limbo += limbo
            self._log(op="settle", gid=gid, actual=actual, limbo=limbo)

    def unsettled(self):
        return dict(self.open)


def preflight(stop, min_package_cost):
    """开跑前：最低套餐（主比较格 + 其控制格 + 最低对数）的预留总额必须装得下，否则报错。"""
    if min_package_cost > stop + 1e-12:
        raise BudgetError(f"最低套餐预留 ${min_package_cost:.2f} 超过停线 ${stop:.2f}，不开跑")
    return True


def group_reservation(per_call_cap, n_calls, retries=2):
    """一组的预留 = 每次调用上界 × 调用数 × (1 + 最多 2 次重试)。"""
    return per_call_cap * n_calls * (1 + retries)
