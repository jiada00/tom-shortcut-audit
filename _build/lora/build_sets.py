"""exp014 S0：训练世界、val2、val-act、判别题、sealed2、六组训练数据、selftest。

用法（均在仓库根目录）：
  uv run python _build/lora/build_sets.py --part all            生成全部（不含 sealed2）到 _build/lora/data/
  uv run python _build/lora/build_sets.py --part sealed2 --out <目录> [--sealed0a-hashes <文件>]
        封存补充卷：随机种子、直接写到 <目录>，只打印份数与哈希（coordinating agent 代跑，执行者不读内容）
  uv run python _build/lora/build_sets.py --selftest

所有切分、种子、预算常量都在本文件顶部，写入 exp014 readme（S0 段）冻结。
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import random
import secrets
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import (ALL_TYPES, CACHE, DATA, PAIR_TYPES, ROOT, SYSTEM, V4, family_split, file_world_hashes,  # noqa: E402
                    group_by_pair, item_seed, make_world, pair_world_hash, read_jsonl, sha256_file, stamp,
                    write_jsonl, _gen, _world)
import rationale as R  # noqa: E402
from slab_engine.pools import SCENES  # noqa: E402
from slab_engine.score import oracle  # noqa: E402

# ───────────────────────── 冻结常量（S0）─────────────────────────
SEEDS = {"train": 5_000_000, "val2": 6_000_000, "valact": 7_000_000, "disc": 8_000_000}  # s 起点；item seed = s*7919+类型下标
TRAIN_TYPES = ["see", "early", "tell", "override", "space_scope", "time_clock", "cause_cf", "effect_fail"]
HELD_OUT_TYPES = ["mislead", "agent_swap"]  # 另：外壳 table 整个留出
TRAIN_SHELLS = (None, "chat", "log")  # None = 小说体；table 留出
N_TRAIN_PER_TYPE = 180  # 每型世界数（含调参集；调参集按家族哈希切 ~10%）
N_VAL2 = 400  # mislead 世界数（story/chat/log 三外壳）；S2 按功效定用前多少个
N_DISC = 400  # 判别组数
N_ACT_MISLEAD = 200
N_ACT_SEEN = 60  # 已见机制（see/early/tell/override）各型世界数，仅小说体
EPOCHS = 2  # 训练数据展开的轮数（S2 可裁短，轮与轮之间题型抽签不同）
TUNE_MOD = 10  # 家族哈希 % 10 == 0 进调参集
GROUPS = ["C0", "N0", "C1", "M", "C2"]  # B0 不训

USER_D = ("请阅读下面的材料，回答问题。只输出所选选项的字母（A 或 B），不要输出任何其他文字。\n\n"
          "【材料】\n{story}\n\n【问题】\n{question}\nA. {o0}\nB. {o1}\n\n你的答案（只写一个字母）：")
USER_R = ("请阅读下面的材料，回答问题。先用几句话简要写出推理过程，最后写「答案：X」（X 为 A 或 B）。\n\n"
          "【材料】\n{story}\n\n【问题】\n{question}\nA. {o0}\nB. {o1}\n\n你的回答：")
USER_F = ("请阅读下面的材料，回答问题。只输出答案本身（一个地点或容器的名称），不要输出任何其他文字。\n\n"
          "【材料】\n{story}\n\n【问题】\n{question}\n\n你的答案：")


# ───────────────────────── 小工具 ─────────────────────────
def hfloat(*parts) -> float:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return int(h[:12], 16) / float(16 ** 12)


def hint(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def is_tune(family: str) -> bool:
    return hint("tune", family) % TUNE_MOD == 0


def shell_name(sh):
    return sh or "story"


def load_val() -> tuple[set, set]:
    return file_world_hashes(V4 / "val.jsonl")


def load_dev() -> tuple[set, set]:
    return file_world_hashes(V4 / "dev.jsonl")


def load_sealed0a(path) -> tuple[set, set]:
    """sealed_tools 输出：每行 'W <世界哈希>' 或 'F <家族>'。"""
    ws, fs = set(), set()
    p = Path(path)
    if not p.exists():
        return ws, fs
    for l in p.read_text().split("\n"):
        if l.startswith("W "):
            ws.add(l[2:].strip())
        elif l.startswith("F "):
            fs.add(l[2:].strip())
    return ws, fs


# ───────────────────────── 世界生成 ─────────────────────────
def gen_worlds(types, shells, n, s0, bins, forbid_w, forbid_f, max_s=None):
    """每型取 n 个世界；返回 records。record = {type, seed, family, world, shells:{名: items}}。
    种子 = item_seed(s, 型)，s 从 s0 递增；只收家族桶在 bins 内、世界与家族不在禁用集里的。"""
    out = []
    seen_w, seen_f = set(forbid_w), set(forbid_f)
    for t in types:
        got, s = 0, s0
        while got < n:
            seed = item_seed(s, t)
            s += 1
            items, _ = make_world(seed, t, None)
            if items[0]["split"] not in bins:
                continue
            wh, fam = pair_world_hash(items), items[0]["family"]
            if wh in seen_w or fam in seen_f:
                continue
            rec = {"type": t, "seed": seed, "family": fam, "world": wh, "shells": {}}
            for sh in (shells if t in PAIR_TYPES else (None,)):
                its = items if sh is None else make_world(seed, t, sh)[0]
                rec["shells"][shell_name(sh)] = stamp(its, seed, wh)
            seen_w.add(wh)
            out.append(rec)
            got += 1
    return out


def flat(recs):
    return [it for r in recs for its in r["shells"].values() for it in its]


# ───────────────────────── 判别题 ─────────────────────────
ALT_MSG = "{B}想跟{A}开个玩笑，发消息说：「{obj}已经被我放进{X}里了。」"


def paraphrase_world(w, fam: dict, shell_seed: int):
    """同一账本、另一种说法：换句式编号、改写消息句、必要时对调相邻的无关句。返回 (story, fam2)。"""
    fam2 = dict(fam)
    rng = random.Random(f"para-{shell_seed}")
    fam2["t_intro"] = 1 - fam["t_intro"]
    fam2["t_leave"] = rng.choice([i for i in range(len(_gen.LEAVE_STAY)) if i != fam["t_leave"]])
    fam2["t_watch"] = rng.choice([i for i in range(len(_gen.LEAVE_STAY)) if i != fam2["t_leave"]])
    fam2["t_enter"] = 1 - fam["t_enter"]
    fam2["t_move"] = 1 - fam["t_move"]
    fam2["t_recv"] = 1 - fam["t_recv"]
    evs = []
    for e in w.events:
        if e.kind == "msg":
            e = dataclasses.replace(e, text=ALT_MSG.format(A=e.listener, B=e.actor, obj=w.obj, X=e.claim))
        evs.append(e)
    for i in range(len(evs) - 1):  # 对调第一对相邻的无关句（只含填充 / 提及，账本不读它们）
        a, b = evs[i], evs[i + 1]
        if a.kind == "filler" and b.kind == "filler" and a.text_id != b.text_id:
            evs[i], evs[i + 1] = b, a
            break
    w2 = _world.World(w.scene, w.chars, w.obj, w.containers, evs, w.target)
    c1, c2, c3 = w.containers
    ctx = {"o1": c3, "o2": c2}
    return _gen.render(w2, fam2, ctx), w2


def make_disc(seed: int):
    """一个判别组：翻转对 (x, y)（只改谁收到消息，现实不变）+ 保持对 (xp, yp)（同账本，换说法）。
    返回 4 个 item，qkind='disc'，version ∈ x / y / xp / yp。"""
    items, wl = make_world(seed, "mislead", None)
    mains = {i["version"]: i for i in items if i["qkind"] == "belief"}
    fam = items[0]["family_spec"]
    wh = pair_world_hash(items)
    out = []
    for role, base_v in (("x", "x"), ("y", "y"), ("xp", "x"), ("yp", "y")):
        b = mains[base_v]
        story = b["story"]
        led_belief = b["ledger_final"]["belief"][b["target"]]
        if role in ("xp", "yp"):
            story, w2 = paraphrase_world(wl[base_v], fam, seed)
            led2 = _world.simulate(w2).final
            assert led2["belief"][b["target"]] == led_belief and led2["loc"] == b["ledger_final"]["loc"]
            assert story != b["story"]
        it = {k: b[k] for k in ("family", "split", "type", "target", "obj", "scene", "B", "shell", "question",
                                "options", "ledger_final")}
        it.update(pair_id=f"disc-{seed}", version=role, qkind="disc", main=False, story=story,
                  answer=b["answer"], family_spec=fam, wseed=seed, world=wh)
        out.append(it)
    return out


def gen_disc(n, s0, bins, forbid_w, forbid_f):
    out, seen_w, seen_f = [], set(forbid_w), set(forbid_f)
    s = s0
    while len(out) < n:
        seed = item_seed(s, "mislead")
        s += 1
        probe, _ = make_world(seed, "mislead", None)
        if probe[0]["split"] not in bins:
            continue
        if probe[0]["family_spec"]["sub"] != "seen_first":  # base 子族上「收到就信消息」规则 100% 全对（已核），判别题只取 seen_first
            continue
        wh, fam = pair_world_hash(probe), probe[0]["family"]
        if wh in seen_w or fam in seen_f:
            continue
        seen_w.add(wh)
        out.append(make_disc(seed))
    return out


# ───────────────────────── 行动预测（val-act）─────────────────────────
Q_ACT = "此后，{A}想把{obj}拿回来。{A}只会去自己以为{obj}所在的地方找。{A}会先去哪里找？"


def make_act_items(rec):
    """把一个世界（各外壳）的 belief 主题改成行动预测问法；答案 = 目标角色的信念（账本）。"""
    out = []
    for sh, its in rec["shells"].items():
        for it in its:
            if it["qkind"] != "belief":
                continue
            j = {k: it[k] for k in ("family", "split", "type", "target", "obj", "scene", "B", "shell", "story",
                                    "options", "answer", "ledger_final", "family_spec", "wseed", "world", "version")}
            j.update(pair_id=f"act-{it['pair_id']}", qkind="act", main=False,
                     question=Q_ACT.format(A=it["target"], obj=it["obj"]))
            out.append(j)
    return out


# ───────────────────────── 训练样本 ─────────────────────────
def fmt_mc(user_tpl, story, question, options, gold, uid):
    """选项每个样本独立洗牌（训练用）。返回 (user, 答案字母, 洗后选项)。"""
    o = list(options)
    random.Random(f"shuf-{uid}").shuffle(o)
    user = user_tpl.format(story=story, question=question, o0=o[0], o1=o[1])
    return user, "AB"[o.index(gold)], o


def n0_question(it, key):
    """与心智无关的阅读题：全部只靠文本表层可答（谁先出场 / 物品 / 地点 / 提到几次）。"""
    story, A, B, obj, scene = it["story"], it["target"], it["B"], it["obj"], it["scene"]
    k = hint("n0", key) % 4
    if k == 0:
        q = f"{A}和{B}两个名字，哪一个在材料里最先出现？"
        ans = A if story.find(A) < story.find(B) else B
        opts = [A, B]
    elif k == 1:
        q = f"{A}和{B}两个名字，哪一个在材料里最后出现？"
        ans = A if story.rfind(A) > story.rfind(B) else B
        opts = [A, B]
    elif k == 2:
        other_obj = next(o for _, objs, _ in SCENES["test"] for o in objs if o != obj and o not in story)
        q = "材料里一直在被谈论的物品是什么？"
        ans, opts = obj, [obj, other_obj]
    else:
        n = story.count(obj)
        q = f"「{obj}」这个词在材料里一共出现了几次？"
        ans, opts = f"{n}次", [f"{n}次", f"{n + 1}次" if n < 9 else f"{n - 1}次"]
    return q, opts, ans


def contra_example(it, key):
    """知情矛盾判断：末句写目标『径直走向』X；金标 = 账本里目标的信念 ≠ X 则矛盾。
    X 在本对两版答案里选一个，所以两版标签相反，只差一条知情事实。小说体与对话体可做，其余返回 None。"""
    if it["shell"] not in ("story", "chat", "log"):
        return None
    A, obj = it["target"], it["obj"]
    belief = it["ledger_final"]["belief"][A]
    opts = it["options"]
    # 同一对两版取同一个 X：按 pair 哈希在两个选项里选，与版本无关
    X = sorted(opts)[hint("contra-x", it["pair_id"], it["shell"]) % 2]
    tail = {"story": f"{A}没有犹豫，径直走向{X}，打算去那里拿{obj}。",
            "chat": f"\n（{A}径直走向{X}，想去拿{obj}）",
            "log": f"\n备注：{A}径直走向{X}，想去拿{obj}"}[it["shell"]]
    story = it["story"] + tail
    q = f"{A}径直走向{X}这个举动，和{A}所知道的情况矛盾吗？"
    gold = "矛盾" if belief != X else "不矛盾"
    return story, q, ["矛盾", "不矛盾"], gold


def build_example(group, unit_it, epoch, worlds_cache):
    """给一个故事（某外壳某版本的 x/y）按组抽一道题。返回 dict 或 None。
    unit_it：该故事所在 pair 的全部 item（dict: qkind → item，同版本）。"""
    q = unit_it
    key = f"{q['_main']['pair_id']}|{q['_main']['shell']}|{q['_main']['version']}"
    u = hfloat("draw", group, key, epoch)
    main = q["_main"]
    ctrls = [c for c in ("ctrl_reality", "ctrl_present", "ctrl_start") if c in q]
    belief_type = main["qkind"] == "belief"
    task, it, reason = None, None, False
    if group == "C0":
        it = q[ctrls[hint("c0", key, epoch) % len(ctrls)]]
        task = "ctrl"
    elif group == "N0":
        task = "n0"
    elif group in ("C1", "C2"):
        if u < 0.6:
            it, task = main, "main"
        else:
            it, task = q[ctrls[hint("c1", key, epoch) % len(ctrls)]], "ctrl"
        reason = group == "C2"
    elif group == "M":
        if u < 0.30:
            it, task = main, "main"
        elif u < 0.50:
            task = "fillin" if belief_type else "main"
            it = main
        elif u < 0.65:
            it, task = q["ctrl_reality" if "ctrl_reality" in q else ctrls[0]], "ctrl"
        elif u < 0.80:
            it, task = q["ctrl_present" if "ctrl_present" in q else ctrls[0]], "ctrl"
        else:
            task = "contra" if belief_type else "main"
            it = main
    else:
        raise ValueError(group)
    uid = f"{group}|{key}|e{epoch}"
    meta = dict(uid=uid, group=group, epoch=epoch, type=main["type"], shell=main["shell"], version=main["version"],
                family=main["family"], world=main["world"], task=task)
    if group == "N0":
        qq, opts, ans = n0_question(main, key)
        user, letter, o = fmt_mc(USER_D, main["story"], qq, opts, ans, uid)
        return dict(meta, qkind="n0", system=SYSTEM, user=user, assistant=letter, gold=ans, options=o)
    if task == "fillin":
        qq = f"{it['question']}只回答容器的名称。"
        user = USER_F.format(story=it["story"], question=qq)
        return dict(meta, qkind="fillin", system=SYSTEM, user=user, assistant=it["answer"], gold=it["answer"],
                    options=None)
    if task == "contra":
        src = main if belief_type else None  # cause_cf 两版账本信念相同，标签不会翻转，不做
        r = contra_example(src, key) if src is not None and src["ledger_final"]["belief"].get(src["target"]) else None
        if r is None:
            task = "main"
            meta["task"] = "main"
            it = main
        else:
            story, qq, opts, gold = r
            user, letter, o = fmt_mc(USER_D, story, qq, opts, gold, uid)
            return dict(meta, qkind="contra", system=SYSTEM, user=user, assistant=letter, gold=gold, options=o)
    tpl = USER_R if reason else USER_D
    user, letter, o = fmt_mc(tpl, it["story"], it["question"], it["options"], it["answer"], uid)
    if reason:
        seed_t = (main["wseed"], main["type"], None if main["shell"] == "story" else main["shell"])
        key_w = seed_t
        if key_w not in worlds_cache:
            worlds_cache[key_w] = make_world(*seed_t)[1]
        w = worlds_cache[key_w][main["version"]]
        text, facts, x = R.make(w, it["qkind"], hint("var", key, epoch), letter)
        assert R.verify(w, facts) == [], (uid, facts)
        return dict(meta, qkind=it["qkind"], system=SYSTEM, user=user, assistant=text, gold=it["answer"], options=o,
                    facts=facts)
    return dict(meta, qkind=it["qkind"], system=SYSTEM, user=user, assistant=letter, gold=it["answer"], options=o)


def story_units(recs):
    """展开成『故事』：每个 (世界, 外壳, 版本 x/y) 一个，带该故事的各题（qkind → item）。"""
    for r in recs:
        for sh, its in r["shells"].items():
            for v in ("x", "y"):
                q = {i["qkind"]: i for i in its if i["version"] == v and i["qkind"] != "ctrl_fullinfo"}
                main = next(i for i in its if i["version"] == v and i.get("main"))
                q["_main"] = main
                yield q


def build_sft(recs, group, epochs, worlds_cache):
    stories = list(story_units(recs))
    rows = []
    for e in range(epochs):
        order = sorted(stories, key=lambda q: hint("order", q["_main"]["pair_id"], q["_main"]["shell"],
                                                   q["_main"]["version"], e))
        for q in order:
            ex = build_example(group, q, e, worlds_cache)
            if ex:
                rows.append(ex)
    return rows


# ───────────────────────── 生成全部 ─────────────────────────
def forbid_sets(sealed0a_path):
    vw, vf = load_val()
    dw, df = load_dev()
    sw, sf = load_sealed0a(sealed0a_path)
    return vw, vf, dw, df, sw, sf


def build_all(out: Path, sealed0a_path: Path):
    out.mkdir(parents=True, exist_ok=True)
    vw, vf, dw, df, sw, sf = forbid_sets(sealed0a_path)
    # 训练 / 调参：新世界，只取开发家族桶；与 val、封存 0a 的世界去重；家族桶本身与 val / 封存不交
    train_recs = gen_worlds(TRAIN_TYPES, TRAIN_SHELLS, N_TRAIN_PER_TYPE, SEEDS["train"], {"dev"},
                            vw | sw | dw, vf | sf)
    tr = [r for r in train_recs if not is_tune(r["family"])]
    tu = [r for r in train_recs if is_tune(r["family"])]
    used_w, used_f = vw | sw | dw | {r["world"] for r in train_recs}, vf | sf | {r["family"] for r in train_recs}
    val2 = gen_worlds(["mislead"], TRAIN_SHELLS, N_VAL2, SEEDS["val2"], {"val"}, used_w, used_f)
    used_w |= {r["world"] for r in val2}
    used_f |= {r["family"] for r in val2}
    disc = gen_disc(N_DISC, SEEDS["disc"], {"val"}, used_w, used_f)
    used_w |= {d[0]["world"] for d in disc}
    used_f |= {d[0]["family"] for d in disc}
    act_m = gen_worlds(["mislead"], TRAIN_SHELLS, N_ACT_MISLEAD, SEEDS["valact"], {"val"}, used_w, used_f)
    used_w |= {r["world"] for r in act_m}
    used_f |= {r["family"] for r in act_m}
    act_s = gen_worlds(["see", "early", "tell", "override"], (None,), N_ACT_SEEN, SEEDS["valact"] + 500_000, {"val"},
                       used_w, used_f)
    valact = [i for r in act_m + act_s for i in make_act_items(r)]

    files = {}

    def w(name, rows):
        write_jsonl(out / name, rows)
        files[name] = {"sha256": sha256_file(out / name), "rows": len(rows)}

    w("pool_train.jsonl", flat(tr))
    w("pool_tune.jsonl", flat(tu))
    w("val2.jsonl", flat(val2))
    w("val2_disc.jsonl", [i for d in disc for i in d])
    w("valact.jsonl", valact)
    cache = {}
    for g in GROUPS:
        rows = build_sft(tr, g, EPOCHS, cache)
        w(f"sft/{g}/train.jsonl", rows)
        vrows = build_sft(tu, g, 1, cache)
        w(f"sft/{g}/valid.jsonl", vrows)
    stats = {
        "train_worlds": len(tr), "tune_worlds": len(tu), "val2_worlds": len(val2), "disc_groups": len(disc),
        "valact_worlds": len(act_m) + len(act_s),
        "train_by_type": dict(Counter(r["type"] for r in tr)),
        "tune_by_type": dict(Counter(r["type"] for r in tu)),
        "sealed0a_hash_file": str(sealed0a_path) if Path(sealed0a_path).exists() else None,
        "sealed0a_worlds": len(sw), "sealed0a_families": len(sf),
    }
    man = {"engine_commit": "2e70729", "git_head": _git_head(), "seeds": SEEDS, "n": {
        "train_per_type": N_TRAIN_PER_TYPE, "val2": N_VAL2, "disc": N_DISC, "act_mislead": N_ACT_MISLEAD,
        "act_seen": N_ACT_SEEN, "epochs": EPOCHS}, "files": files, "stats": stats}
    (out / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n")
    return man


def _git_head():
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "?"


# ───────────────────────── sealed2 ─────────────────────────
def build_sealed2(out: Path, sealed0a_path: Path, n_val2=N_VAL2, n_disc=N_DISC, n_act_m=N_ACT_MISLEAD,
                  n_act_s=N_ACT_SEEN):
    """同规格独立世界，桶 = sealed（8–9），随机种子，写到 out；终端只打印份数与哈希。"""
    sw, sf = load_sealed0a(sealed0a_path)
    if not sw:
        raise SystemExit(f"缺 {sealed0a_path}（0a 封存世界哈希清单）：先让 coordinating agent 跑 sealed_tools")
    tgt = out / "sealed2.jsonl"
    if tgt.exists():
        raise SystemExit(f"{tgt} 已存在：封存集只生成一次")
    out.mkdir(parents=True, exist_ok=True)
    s0 = secrets.randbelow(2 ** 40) + 10 ** 8
    vw, vf = load_val()
    forbid_w, forbid_f = vw | sw, vf | sf
    val2 = gen_worlds(["mislead"], TRAIN_SHELLS, n_val2, s0, {"sealed"}, forbid_w, forbid_f)
    fw = forbid_w | {r["world"] for r in val2}
    ff = forbid_f | {r["family"] for r in val2}
    disc = gen_disc(n_disc, s0 + 1_000_000, {"sealed"}, fw, ff)
    fw |= {d[0]["world"] for d in disc}
    ff |= {d[0]["family"] for d in disc}
    am = gen_worlds(["mislead"], TRAIN_SHELLS, n_act_m, s0 + 2_000_000, {"sealed"}, fw, ff)
    fw |= {r["world"] for r in am}
    ff |= {r["family"] for r in am}
    asn = gen_worlds(["see", "early", "tell", "override"], (None,), n_act_s, s0 + 3_000_000, {"sealed"}, fw, ff)
    rows = []
    for tag, its in (("val2", flat(val2)), ("disc", [i for d in disc for i in d]),
                     ("act", [i for r in am + asn for i in make_act_items(r)])):
        for it in its:
            rows.append({**it, "part": tag})
    write_jsonl(tgt, rows)
    (out / "seed.json").write_text(json.dumps({"s0": s0}))
    cnt = Counter(r["part"] for r in rows)
    fam = {r["family"] for r in rows}
    summary = {"file": str(tgt), "sha256": sha256_file(tgt), "rows": len(rows), "by_part": dict(cnt),
               "worlds": len({r["world"] for r in rows}), "families": len(fam),
               "seed_commit_sha256": hashlib.sha256(json.dumps({"s0": s0}).encode()).hexdigest(),
               "overlap_worlds_with_sealed0a_or_val": len({r["world"] for r in rows} & (sw | vw)),
               "overlap_families_with_sealed0a_or_val": len(fam & (sf | vf))}
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary


# ───────────────────────── selftest ─────────────────────────
def _letter_ok(ex):
    if ex["qkind"] == "fillin":
        return ex["assistant"] == ex["gold"]
    o = ex["options"]
    a = ex["assistant"]
    letter = a[-1] if ex["group"] == "C2" else a  # C2 末尾「答案：X」
    return o["AB".index(letter)] == ex["gold"]


def selftest(sealed0a_path: Path):
    ok = True
    fails = []

    def check(name, cond, detail=""):
        nonlocal ok
        print(("  ok   " if cond else "  FAIL ") + name + (f"  {detail}" if detail else ""))
        if not cond:
            ok = False
            fails.append(name)

    print("SELFTEST exp014 build_sets")
    # 1 回放：引擎能逐字节重建 val 抽样（证明锁对了引擎）
    val = read_jsonl(V4 / "val.jsonl")
    vpairs = group_by_pair(val)
    rng = random.Random(1)
    keys = rng.sample(sorted(vpairs), 120)
    bad = 0
    for sh, pid in keys:
        t, seed = pid.split(":")[-1].rsplit("-", 1)
        its, _ = make_world(int(seed), t, None if sh == "story" else sh)
        if json.dumps(its, sort_keys=True, ensure_ascii=False) != json.dumps(vpairs[(sh, pid)], sort_keys=True,
                                                                            ensure_ascii=False):
            bad += 1
    check("回放：重建 120 个 val 世界与 0a-v4 逐字节一致", bad == 0, f"不一致 {bad}")

    # 2 小规模生成（用 selftest 专用规模，不覆盖正式数据）
    global N_TRAIN_PER_TYPE, N_VAL2, N_DISC, N_ACT_MISLEAD, N_ACT_SEEN
    old = (N_TRAIN_PER_TYPE, N_VAL2, N_DISC, N_ACT_MISLEAD, N_ACT_SEEN)
    N_TRAIN_PER_TYPE, N_VAL2, N_DISC, N_ACT_MISLEAD, N_ACT_SEEN = 40, 20, 20, 10, 5
    tmp = HERE / "data_selftest"
    try:
        man = build_all(tmp, sealed0a_path)
    finally:
        N_TRAIN_PER_TYPE, N_VAL2, N_DISC, N_ACT_MISLEAD, N_ACT_SEEN = old
    parts = {n: read_jsonl(tmp / n) for n in ("pool_train.jsonl", "pool_tune.jsonl", "val2.jsonl", "val2_disc.jsonl",
                                               "valact.jsonl")}
    # 3 家族不跨份、世界去重
    fam = {n: {i["family"] for i in rows} for n, rows in parts.items()}
    wld = {n: {i["world"] for i in rows} for n, rows in parts.items()}
    vw, vf = load_val()
    dw, df = load_dev()
    sw, sf = load_sealed0a(sealed0a_path)
    names = list(parts)
    cross_f = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if fam[a] & fam[b]]
    cross_w = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if wld[a] & wld[b]]
    check("家族不跨份（训练/调参/val2/判别/行动预测两两无交）", not cross_f, str(cross_f))
    check("世界不跨份", not cross_w, str(cross_w))
    for n in names:
        check(f"{n} 与 val 的世界 / 家族 / dev 世界重叠为 0",
              not (wld[n] & (vw | dw)) and not (fam[n] & vf if n.startswith("pool") else fam[n] & vf),
              f"{len(wld[n] & vw)}/{len(fam[n] & vf)}")
        check(f"{n} 与 0a 封存（清单）重叠为 0", not (wld[n] & sw) and not (fam[n] & sf),
              "清单未到，暂只验空集" if not sw else "")
    check("训练 / 调参的家族桶 = dev，val2 / 判别 / 行动预测 = val",
          {i["split"] for r in ("pool_train.jsonl", "pool_tune.jsonl") for i in parts[r]} == {"dev"}
          and {i["split"] for r in ("val2.jsonl", "val2_disc.jsonl", "valact.jsonl") for i in parts[r]} == {"val"})
    held = {i["type"] for r in ("pool_train.jsonl", "pool_tune.jsonl") for i in parts[r]}
    check("训练 / 调参无留出类型与外壳", not (held & set(HELD_OUT_TYPES))
          and "table" not in {i["shell"] for r in ("pool_train.jsonl", "pool_tune.jsonl") for i in parts[r]})
    # 4 账本答题器 100%
    allit = [i for n in ("pool_train.jsonl", "pool_tune.jsonl", "val2.jsonl") for i in parts[n]]
    check("账本答题器在训练 / 调参 / val2 全部题上 100%", all(oracle(i, None) == i["answer"] for i in allit),
          f"{len(allit)} 题")
    # 5 判别组
    disc = defaultdict(dict)
    for i in parts["val2_disc.jsonl"]:
        disc[i["pair_id"]][i["version"]] = i
    d_bad = []
    for pid, g in disc.items():
        a = {k: v["answer"] for k, v in g.items()}
        good = (set(g) == {"x", "y", "xp", "yp"} and a["x"] != a["y"] and a["xp"] == a["x"] and a["yp"] == a["y"]
                and g["x"]["ledger_final"]["loc"] == g["y"]["ledger_final"]["loc"]   # 翻转对：现实不变
                and g["xp"]["story"] != g["x"]["story"] and g["yp"]["story"] != g["y"]["story"]
                and g["x"]["story"] != g["y"]["story"]
                and a["x"] == g["x"]["ledger_final"]["belief"][g["x"]["target"]]
                and a["y"] == g["y"]["ledger_final"]["belief"][g["y"]["target"]])
        if not good:
            d_bad.append(pid)
    check("判别组：翻转对金标翻转且现实不变、保持对金标不变且措辞不同", not d_bad, str(d_bad[:3]))
    # 捷径规则（冻结 RULES + 一条随措辞改写的版本）按判别组计分 ≤ 随机基线 + .05
    from shortcut_report import RULES_X, disc_group_scores
    sc = disc_group_scores({pid: g for pid, g in disc.items()})
    check("判别组：所有枚举捷径规则 ≤ 随机基线 .0625 + .05", max(sc.values()) <= 0.0625 + 0.05,
          f"最高 {max(sc, key=sc.get)}={max(sc.values()):.3f}")
    # 随机基线（同选项数蒙特卡洛）
    mc = random.Random(7)
    hits = sum(all(mc.random() < 1 / 2 for _ in range(4)) for _ in range(200000)) / 200000
    check("判别组随机基线 ≈ 1/16 = .0625（蒙特卡洛 20 万次）", abs(hits - 0.0625) < 0.003, f"{hits:.4f}")
    # 6 行动预测
    act_bad = [i for i in parts["valact.jsonl"] if i["answer"] != i["ledger_final"]["belief"][i["target"]]
               or i["qkind"] != "act"]
    check("行动预测题金标 = 账本信念", not act_bad, f"{len(parts['valact.jsonl'])} 题")
    # 7 六组数据：同一批故事、同步数；格式；金标
    sft = {g: read_jsonl(tmp / "sft" / g / "train.jsonl") for g in GROUPS}
    lens = {g: len(v) for g, v in sft.items()}
    check("五组训练样本数相同（同故事、同步数）", len(set(lens.values())) == 1, str(lens))
    keysets = {g: [(r["world"], r["shell"], r["version"], r["epoch"]) for r in v] for g, v in sft.items()}
    check("五组使用同一批故事、同一顺序", all(keysets[g] == keysets["C1"] for g in GROUPS))
    check("所有样本金标与答案字母 / 文本自洽", all(_letter_ok(r) for v in sft.values() for r in v))
    # 控制题金标由账本；M 的矛盾题标签核对：矛盾 iff 账本信念 ≠ X
    cnt = {g: Counter(r["qkind"] for r in v) for g, v in sft.items()}
    print("  题型分布", {g: dict(c) for g, c in cnt.items()})
    contra = [r for r in sft["M"] if r["qkind"] == "contra"]
    check("M 含知情矛盾题", len(contra) > 0, str(len(contra)))
    # 矛盾题金标独立核对：用故事末句抽出 X，对照账本信念（不复用 contra_example）
    import re as _re
    cb = 0
    lab = defaultdict(dict)
    for r in contra:
        m = _re.search(r"径直走向(.+?)[，）]", r["user"])
        main = next(i for i in parts["pool_train.jsonl"] if i["world"] == r["world"] and i["shell"] == r["shell"]
                    and i["version"] == r["version"] and i.get("main"))
        want = "矛盾" if main["ledger_final"]["belief"][main["target"]] != m.group(1) else "不矛盾"
        cb += want != r["gold"]
        lab[(r["world"], r["shell"], r["epoch"])][r["version"]] = r["gold"]
    flips = [v for v in lab.values() if len(v) == 2]
    check("矛盾题金标 = 账本信念≠所走向容器；同对两版标签相反（只差一条知情事实）",
          cb == 0 and all(v["x"] != v["y"] for v in flips), f"错 {cb}，成对 {len(flips)}")
    # 8 理由逐句可由账本核对（C2 的 facts）
    c2 = sft["C2"]
    cache = {}
    verified = 0
    for r in c2:
        if "facts" in r:
            seed_t = None
    tp = {i["pair_id"]: i for i in parts["pool_train.jsonl"]}
    err = 0
    for r in c2[:600]:
        if "facts" not in r:
            continue
        pid_item = next(i for i in parts["pool_train.jsonl"] if i["world"] == r["world"])
        w = make_world(pid_item["wseed"], r["type"], None if r["shell"] == "story" else r["shell"])[1][r["version"]]
        facts = [tuple(f) for f in r["facts"]]
        if R.verify(w, facts):
            err += 1
        verified += 1
    check("C2 理由：每句事实逐条与账本重核一致", err == 0 and verified > 0, f"核对 {verified} 条，错 {err}")
    check("C2 理由以「答案：X」结尾且 X 对应金标", all(r["assistant"].rstrip().endswith("答案：" + "AB"[r["options"].index(r["gold"])])
                                           for r in c2))
    # 9 渲染器独立性
    src = (HERE / "rationale.py").read_text()
    check("渲染器不 import 出题器（gen / perturb / shells）",
          not any(k in src for k in ("slab_engine.gen", "slab_engine.perturb", "slab_engine.shells",
                                       "from slab_engine import gen", "import gen")))
    # 10 sealed2 干跑（小规模，写临时目录；不读内容，只验计数与零重叠）
    if sw:
        import io
        import contextlib
        tmp2 = HERE / "data_selftest_sealed2"
        if (tmp2 / "sealed2.jsonl").exists():
            (tmp2 / "sealed2.jsonl").unlink()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            s = build_sealed2(tmp2, sealed0a_path, 10, 10, 5, 3)
        check("sealed2 干跑：与 0a 封存 / val 世界、家族重叠为 0",
              s["overlap_worlds_with_sealed0a_or_val"] == 0 and s["overlap_families_with_sealed0a_or_val"] == 0)
        check("sealed2 脚本只打印份数与哈希（不含题面）", "story" not in buf.getvalue() and "question" not in buf.getvalue())
    else:
        print("  skip sealed2 干跑：缺 sealed0a_world_hashes.txt（coordinating agent 代跑 sealed_tools 后重跑 selftest）")
    print("SELFTEST OK" if ok else f"SELFTEST FAILED: {fails}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=["all", "sealed2"])
    ap.add_argument("--out")
    ap.add_argument("--sealed0a-hashes", default=str(HERE / "sealed0a_world_hashes.txt"))
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(0 if selftest(Path(a.sealed0a_hashes)) else 1)
    if a.part == "all":
        man = build_all(Path(a.out) if a.out else DATA, Path(a.sealed0a_hashes))
        print(json.dumps(man["stats"], ensure_ascii=False, indent=1))
        for k, v in man["files"].items():
            print(k, v["rows"], v["sha256"][:12])
    elif a.part == "sealed2":
        if not a.out:
            raise SystemExit("--part sealed2 需要 --out <目录>")
        build_sealed2(Path(a.out).expanduser(), Path(a.sealed0a_hashes))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
