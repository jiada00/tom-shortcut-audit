"""exp014 共用件：引擎导入、世界哈希、世界生成（带账本）、jsonl 读写。
引擎锁 2e70729（取法见 docs/experiments/exp014-lora-belief/readme.md）。本文件只读引擎，不改。
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE_DIR = HERE / "engine-2e70729" / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from slab_engine import gen as _gen  # noqa: E402
from slab_engine import perturb as _perturb  # noqa: E402
from slab_engine import world as _world  # noqa: E402
from slab_engine.gen import PAIR_TYPES, family_split  # noqa: E402
from slab_engine.perturb import TYPES as PERTURB_TYPES  # noqa: E402

ALL_TYPES = PAIR_TYPES + PERTURB_TYPES  # 下标参与种子：seed = s*7919 + ALL_TYPES.index(t)，与引擎 generate 一致
ROOT = HERE.parent.parent
V4 = ROOT / "_build" / "0a-v4"  # 链接，只读
DATA = HERE / "data"
CACHE = Path(__import__("os").environ.get("TOMAUDIT_CACHE", str(Path.home() / ".cache" / "tomaudit"))) / "exp014"

SYSTEM = "你是一个认真阅读材料、回答选择题的助手。"  # 与 exp007/009 同


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f]


def write_jsonl(p, rows):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def world_hash(it: dict) -> str:
    """世界级哈希：与外壳、版本、题种无关。同一世界的 x/y 两版、各外壳共用一个。
    内容 = 类型 + 家族 + 场景 + 目标 + B + 物品 + x 版账本终态（物品位置、目标信念）的容器名。
    不含题面，所以封存集也能只交哈希清单。"""
    return hashlib.sha256(json.dumps(
        [it["type"], it["family"], it["scene"], it["target"], it["B"], it["obj"], it["_wx"]],
        ensure_ascii=False).encode()).hexdigest()[:16]


def _wx_of(items: list[dict]) -> list:
    x = next(i for i in items if i["version"] == "x" and i["qkind"] in ("belief", "reality", "cf"))
    fin = x["ledger_final"]
    return [fin["loc"], fin["belief"][x["target"]]]


def pair_world_hash(items: list[dict]) -> str:
    """一个世界的一组题（同 pair 的各版本）→ 世界哈希。"""
    t = dict(items[0])
    t["_wx"] = _wx_of(items)
    return world_hash(t)


def world_hash_from_pair_items(items: list[dict]) -> str:
    return pair_world_hash(items)


def group_by_pair(items):
    """按 (shell, pair_id) 分组；返回 dict。"""
    d: dict = {}
    for it in items:
        d.setdefault((it["shell"], it["pair_id"]), []).append(it)
    return d


def file_world_hashes(path) -> tuple[set, set]:
    """读一个 0a 格式 jsonl，返回 (世界哈希集合, 家族集合)。供去重与封存清单用。"""
    items = read_jsonl(path)
    ws, fs = set(), set()
    for k, its in group_by_pair(items).items():
        ws.add(pair_world_hash(its))
        fs.add(its[0]["family"])
    return ws, fs


class _Rec:
    """记录引擎 make_pair 过程中构造的 World，供取事件（做理由、改写）。"""

    def __init__(self):
        self.worlds = []

    def factory(self, *a, **k):
        w = _world.World(*a, **k)
        self.worlds.append(w)
        return w


def make_world(seed: int, ptype: str, shell: str | None = None):
    """调引擎 make_pair 出一个世界（一个 pair 的全部题）并带回 World 对象。
    返回 (items, worlds)；worlds = {"x":World,"y":World,"full":World|None}。
    shell 只对第一步五型有效。"""
    rec = _Rec()
    old_g, old_p = _gen.World, _perturb.World
    _gen.World = rec.factory
    _perturb.World = rec.factory
    try:
        if ptype in PAIR_TYPES:
            items = _gen.make_pair(seed, ptype, shell=shell)
        else:
            assert shell in (None, "story"), "第二步各型不换外壳"
            items = _perturb.make_pair(seed, ptype)
    finally:
        _gen.World, _perturb.World = old_g, old_p
    ws = rec.worlds
    if ptype == "time_clock":  # 先有两个控制题账本核对用的世界
        ws = ws[2:]
    worlds = {"x": ws[0], "y": ws[1], "full": ws[2] if len(ws) > 2 else None}
    return items, worlds


def item_seed(s: int, ptype: str) -> int:
    return s * 7919 + ALL_TYPES.index(ptype)


def shells_for(ptype: str, shells: tuple) -> list:
    """第一步五型可换外壳；其它型只有小说体。shells 里的 None 表示小说体。"""
    if ptype in PAIR_TYPES:
        return list(shells)
    return [None]


def stamp(items: list[dict], seed: int, whash: str):
    for it in items:
        it["wseed"] = seed
        it["world"] = whash
    return items
