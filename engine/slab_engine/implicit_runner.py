"""exp006 调用编排：提示构造、分组、预留/结算、重试、断点续跑。调用函数可注入（测试用假调用）。
提示只含故事 + 本题问题与选项；每题单独、无历史。留存实际发送的 system/user。"""
from __future__ import annotations

import json
import time
from collections import defaultdict
from pathlib import Path

from .implicit_budget import Budget, group_reservation
from .implicit_stats import parse_answer

SYSTEM = "你是一个认真阅读材料、回答选择题的助手。"
USER = ("请阅读下面的材料，回答问题。只输出所选选项的字母（A 或 B），不要输出任何其他文字。\n\n"
        "【材料】\n{story}\n\n【问题】\n{question}\nA. {o0}\nB. {o1}\n\n你的答案（只写一个字母）：")


def build_prompt(it):
    """返回 (system, user)。只用 it 自己的 story/question/options，不引用同组其他题。"""
    return SYSTEM, USER.format(story=it["story"], question=it["question"], o0=it["options"][0], o1=it["options"][1])


def group_id(it):
    """匹配组：T1 main = pair_id（隐含/明写 × x/y）；T2 main = pair_id（x/y × 三问）；控制 = 每题自成一组。"""
    if it["pool"] == "ctrl":
        return it["key"]
    return it["pair_id"]


def make_groups(items):
    g = defaultdict(list)
    for it in items:
        g[group_id(it)].append(it)
    return dict(g)


def load_done(path):
    done = {}
    p = Path(path)
    if p.exists():
        for line in open(p):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("status") == "ok":
                done[r["key"]] = r
    return done


def run_group(gid, group, call, budget: Budget, raw_path, per_call_cap, lock, need_after=0.0, config="", retries=2, sleep=time.sleep):
    """跑一整组。先按（缺失题数 × 单次上界 × (1+重试)）预留；预留不到 → 返回 'refused'，不留半对。
    调用抛 TimeoutError → 该次上界进 limbo（继续占额）。返回 'ok' / 'refused' / 'skipped'。"""
    done = load_done(raw_path)
    todo = [it for it in group if it["key"] not in done]
    if not todo:
        return "skipped"
    if not budget.try_reserve(gid, group_reservation(per_call_cap, len(todo), retries), need_after):
        return "refused"
    actual, limbo = 0.0, 0.0
    for it in todo:
        system, user = build_prompt(it)
        atts, err = [], None
        for _ in range(1 + retries):  # 首答 + 重试 ≤2（只救解析失败）
            try:
                r = call(system, user)
            except TimeoutError as e:
                limbo += per_call_cap
                err = repr(e)[:200]
                break
            except Exception as e:  # 上游错误：不计费、不重试，该题缺失
                err = repr(e)[:200]
                break
            actual += r["cost"]
            pa = parse_answer(r["text"])
            atts.append(dict(raw=r["text"], parsed=pa, in_tok=r.get("in_tok"), out_tok=r.get("out_tok"), cost=r["cost"]))
            if pa is not None:
                break
        rec = dict(key=it["key"], gid=gid, config=config, ts=time.strftime("%Y-%m-%dT%H:%M:%S%z"), qkind=it["qkind"],
                   task=it["task"], cond=it["cond"], level=it["level"], pair_id=it["pair_id"], version=it["version"], pool=it["pool"],
                   prompt_system=system, prompt_user=user)
        if atts:
            rec.update(status="ok", raw_first=atts[0]["raw"], parsed_first=atts[0]["parsed"], raw=atts[-1]["raw"],
                       parsed=atts[-1]["parsed"], n_attempts=len(atts), attempts=atts, cost=sum(a["cost"] for a in atts))
        else:
            rec.update(status="fail", error=err)
        with lock:
            with open(raw_path, "a") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    budget.settle(gid, actual, limbo)
    return "ok"


def recover(budget: Budget, raw_paths, per_call_cap):
    """断点续跑：上次崩溃留下的开放预留 → 按 raw 中该组已记录的费用结算，另留一次单次上界进 limbo（可能有一个在途调用未结算）。"""
    cost_by_gid = defaultdict(float)
    for rp in ([raw_paths] if isinstance(raw_paths, (str, Path)) else raw_paths):
        for r in load_done(rp).values():
            cost_by_gid[r["gid"]] += r["cost"]
    for gid in list(budget.unsettled()):
        budget.settle(gid, cost_by_gid.get(gid, 0.0), per_call_cap)
