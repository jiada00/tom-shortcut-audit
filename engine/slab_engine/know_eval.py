"""exp023 评测管线（010 §九 / §十一 / §十二 / §十三；先例 exp003、`_build/h0flag-v1/run.py`、`_build/opusfix/common.py`）。

提示词版本 PROMPT_VERSION 写进每条输出。主口径：同题同提示、选项按题里顺序标 A–D、只要一个字母。

解析器 `parse_answer(raw, options)`（只认一个选项；认不出的原样存、记无效，主判「无效计错」T14）：
  先 NFKC、去 <think>…</think>（未闭合 → 无效）、去 markdown 记号，再按序试：
  R1 整段只有一个字母（A–D / a–d，可带括号与句读）；
  R2 整段只有一个序号 1–4（超出选项数 → 无效）；
  R3 「答案 / 选择 / 最终答案 / answer ＋ [:：是为] ＋ 字母」——取**首个非空行或末个非空行**，两者都命中且不一致 → 无效；
     字母后面只许句读，或「句读 + 与该字母选项逐字相同的原文」；
  R4 「字母 + 句读 + 选项原文」整段（原文须与该字母的选项逐字相同，否则无效）；
  R5 整段是某一个选项的原文（去句末句号；多个选项相同则无效）；
  R6 多行时，末个非空行只有一个大写字母（kw-p1 冒烟后补：Opus 常在答案前先写一段分析；严格口径另报「不含 R6」）。
  其余（空、长篇分析没有答案行、多个字母 / 「A 或 B」、字母越界、字母与原文矛盾）一律无效，reason 写明。
判分：成对 P（同一对两版都答对）、单题、按格 / 型汇总、位置选择率（只数有效输出）、两次一致率、控制题三类。
调用：claude -p 隔离环境（opusfix 做法）/ codex exec / DeepSeek 官方 API（密钥只在进程内存里）。断点续跑，原始输出逐条落盘。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
import time
import unicodedata
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .know_gen import cell_role

PROMPT_VERSION = "kw-p1"
SYSTEM = "你是一个认真阅读材料、回答选择题的助手。"
USER_T = ("请阅读下面的材料，回答问题。只输出所选选项的字母（A、B、C 或 D），不要输出任何其他文字。\n\n"
          "【材料】\n{story}\n\n【问题】\n{question}\n{opts}\n\n你的答案（只写一个字母）：")
LETTERS = "ABCD"
GATES = dict(real=.95, pres=.90, full=.80)  # T1
RETRY_INVALID = 2  # claude caller：解析失败重试次数（opusfix 先例）；控制题与主题目同口径


def user_msg(it):
    return USER_T.format(story=it["story"], question=it["question"],
                         opts="\n".join(f"{LETTERS[i]}. {o}" for i, o in enumerate(it["options"])))


# ───────────────────────── 解析器 ─────────────────────────

_PUNCT = r"[）)\]】.．、。:：,，;；!！]*"
_OPEN = r"[（(\[【]?"


def _clean(raw):
    t = unicodedata.normalize("NFKC", raw or "")
    t = re.sub(r"<think(?:ing)?>.*?</think(?:ing)?>", "", t, flags=re.S | re.I)
    if re.search(r"<think(?:ing)?>", t, re.I):
        return None
    t = t.replace("**", "").replace("__", "").replace("`", "")
    return t.strip()


def _strip_end(s):
    return s.strip().rstrip("。.．！!").strip()


def parse_answer(raw, options):
    """返回 dict(idx=选项下标或 None, rule=命中规则或无效原因)。"""
    n = len(options)
    t = _clean(raw)
    if t is None:
        return dict(idx=None, rule="invalid:unclosed_think")
    if not t:
        return dict(idx=None, rule="invalid:empty")

    def letter_ok(ch):
        i = LETTERS.find(ch.upper())
        return i if 0 <= i < n else None

    m = re.fullmatch(r"<answer>\s*([A-Za-z])\s*</answer>", t, re.I)  # R7（ctl2 补）：整段只有 <answer>X</answer>
    if m:
        i = letter_ok(m.group(1))
        return dict(idx=i, rule="R7") if i is not None else dict(idx=None, rule="invalid:letter_out_of_range")
    m = re.fullmatch(_OPEN + r"([A-Za-z])" + _PUNCT, t)
    if m:
        i = letter_ok(m.group(1))
        return dict(idx=i, rule="R1") if i is not None else dict(idx=None, rule="invalid:letter_out_of_range")
    m = re.fullmatch(_OPEN + r"(\d)" + _PUNCT, t)
    if m:
        i = int(m.group(1)) - 1
        return dict(idx=i, rule="R2") if 0 <= i < n else dict(idx=None, rule="invalid:number_out_of_range")
    lines = [l.strip() for l in t.splitlines() if l.strip()]
    lab = re.compile(r"(?:答案|选择|最终答案|answer)\s*[:：是为]?\s*" + _OPEN + r"([A-Za-z])(.*)", re.I)
    got = []
    for l in lines[:1] + lines[-1:]:
        mm = lab.fullmatch(l)
        if not mm:
            continue
        i = letter_ok(mm.group(1))
        rest = mm.group(2).strip()
        if i is None:
            got.append(("bad", "letter_out_of_range"))
            continue
        rest2 = re.sub(r"^" + _PUNCT, "", rest).strip()
        if rest2 == "" or _strip_end(rest2) == _strip_end(options[i]):
            got.append((i, "R3"))
        else:
            got.append(("bad", "label_trailing_text"))
    if got:
        vals = {g[0] for g in got}
        if len(vals) == 1 and "bad" not in vals:
            return dict(idx=got[0][0], rule="R3")
        if "bad" in vals:
            return dict(idx=None, rule="invalid:" + [g[1] for g in got if g[0] == "bad"][0])
        return dict(idx=None, rule="invalid:first_last_disagree")
    m = re.fullmatch(_OPEN + r"([A-Za-z])" + _PUNCT + r"\s*(.+)", t, re.S)
    if m and len(m.group(2)) > 1:
        i = letter_ok(m.group(1))
        if i is not None and _strip_end(m.group(2)) == _strip_end(options[i]):
            return dict(idx=i, rule="R4")
        if i is not None and m.group(1).isupper() and len(lines) == 1 and any(_strip_end(m.group(2)) == _strip_end(o) for o in options):
            return dict(idx=None, rule="invalid:letter_text_conflict")
    hit = [i for i, o in enumerate(options) if _strip_end(t) == _strip_end(o)]
    if len(hit) == 1:
        return dict(idx=hit[0], rule="R5")
    if len(lines) > 1:  # R6（kw-p1 冒烟后补，见 010 §0.6 修订）：长文后单独成行的末行字母 / 序号
        m = re.fullmatch(_OPEN + r"([A-Za-z])" + _PUNCT, lines[-1])
        if m and m.group(1).isupper():  # 末行只认大写，避免把英文单词 a / I 当答案
            i = letter_ok(m.group(1))
            if i is not None:
                return dict(idx=i, rule="R6")
    if len(hit) > 1:
        return dict(idx=None, rule="invalid:duplicate_option_text")
    return dict(idx=None, rule="invalid:no_answer_found" if len(t) > 12 else "invalid:unrecognized")


# ───────────────────────── 判分 ─────────────────────────

def _acc(k, n):
    return k / n if n else None


def summarize(items, preds, preds2=None):
    """items：题 dict（id / type / tier / pair / ver / gold；控制题另有 ctl）。preds：{id: 选项下标 | None}。
    缺失或无效都算错（T14）。返回 dict：cells / types / overall / position / valid_rate / consistency / controls。"""
    main = [it for it in items if "ctl" not in it]
    ctl = [it for it in items if "ctl" in it]
    ok = lambda it: preds.get(it["id"]) == it["gold"]  # noqa: E731  None 永不等于 gold → 无效计错
    val = lambda it: preds.get(it["id"]) is not None  # noqa: E731
    byc = defaultdict(list)
    for it in main:
        byc[(it["type"], it["tier"])].append(it)
    cells = {}
    for (t, k), its in sorted(byc.items()):
        pr = defaultdict(dict)
        for it in its:
            pr[it["pair"]][it["ver"]] = it
        pairs = [(p[0], p[1]) for p in pr.values() if 0 in p and 1 in p]
        both_ok = sum(ok(a) and ok(b) for a, b in pairs)
        both_val = [(a, b) for a, b in pairs if val(a) and val(b)]
        cells[f"{t}{k}"] = dict(type=t, tier=k, role=cell_role(t, k), n_pairs=len(pairs), P=_acc(both_ok, len(pairs)),
                                P_valid_only=_acc(sum(ok(a) and ok(b) for a, b in both_val), len(both_val)), n_pairs_both_valid=len(both_val),
                                single=_acc(sum(ok(it) for it in its), len(its)),
                                single_valid_only=_acc(sum(ok(it) for it in its if val(it)), sum(val(it) for it in its)),
                                valid_rate=_acc(sum(val(it) for it in its), len(its)))
    types = {}
    for t in sorted({c[0] for c in byc}):
        ks = [v for v in cells.values() if v["type"] == t]  # v8：按型字段分组（二字母型 AM / DM 不能取 k[0]）
        its = [it for it in main if it["type"] == t]
        types[t] = dict(P=sum(c["P"] * c["n_pairs"] for c in ks) / sum(c["n_pairs"] for c in ks),
                        single=_acc(sum(ok(it) for it in its), len(its)),
                        valid_rate=_acc(sum(val(it) for it in its), len(its)))
    tp = sum(round(c["P"] * c["n_pairs"]) for c in cells.values())
    tn = sum(c["n_pairs"] for c in cells.values())
    overall = dict(P_pooled=_acc(tp, tn), P_pooled_k_n=[tp, tn], P_pooled_wilson95=wilson(tp, tn),
                   P_type_equal=(sum(v["P"] for v in types.values()) / len(types)) if types else None,
                   single=_acc(sum(ok(it) for it in main), len(main)),
                   valid_rate=_acc(sum(val(it) for it in main), len(main)), n_items=len(main))
    # v8（Q23）：按 role 分表。main 表只合并 role=main 的格（A/D/E/AM/DM），diag 表合并 B/C1/C2，dropped（C0）只列格
    by_role = {}
    for r in ("main", "diag", "dropped"):
        cs_r = {k: v for k, v in cells.items() if v["role"] == r}
        its_r = [it for it in main if cell_role(it["type"], it["tier"]) == r]
        kp = sum(round(c["P"] * c["n_pairs"]) for c in cs_r.values())
        np_ = sum(c["n_pairs"] for c in cs_r.values())
        by_role[r] = dict(cells=sorted(cs_r), P_pooled=_acc(kp, np_), P_pooled_k_n=[kp, np_], P_pooled_wilson95=wilson(kp, np_) if np_ else None,
                          single=_acc(sum(ok(it) for it in its_r), len(its_r)), valid_rate=_acc(sum(val(it) for it in its_r), len(its_r)))
    picks = Counter(preds[it["id"]] for it in main if preds.get(it["id"]) is not None)
    nv = sum(picks.values())
    position = {LETTERS[i]: _acc(picks.get(i, 0), nv) for i in range(4)}
    out = dict(cells=cells, types=types, overall=overall, main=by_role["main"], diag=by_role["diag"], by_role=by_role, position=position,
               max_position=max((v for v in position.values() if v is not None), default=None))
    if preds2 is not None:
        both = [it for it in items if it["id"] in preds and it["id"] in preds2]
        out["consistency"] = dict(
            agree_all=_acc(sum(preds[it["id"]] == preds2[it["id"]] for it in both), len(both)),
            agree_both_valid=_acc(sum(preds[it["id"]] == preds2[it["id"]] for it in both
                                      if preds[it["id"]] is not None and preds2[it["id"]] is not None),
                                  sum(1 for it in both if preds[it["id"]] is not None and preds2[it["id"]] is not None)),
            n=len(both))
    if ctl:
        cs = defaultdict(list)
        for it in ctl:
            cs[(it["ctl"], it["type"])].append(it)
            cs[(it["ctl"], "ALL")].append(it)
        out["controls"] = {f"{k}/{t}": dict(n=len(v), acc=_acc(sum(ok(it) for it in v), len(v)),
                                            valid_rate=_acc(sum(val(it) for it in v), len(v))) for (k, t), v in sorted(cs.items())}
        out["control_gate"] = {k: dict(acc=out["controls"][f"{k}/ALL"]["acc"], line=GATES[k],
                                       passed=(out["controls"][f"{k}/ALL"]["acc"] or 0) >= GATES[k])
                               for k in GATES if f"{k}/ALL" in out["controls"]}
    return out


def impossible_verdict(s, flagship):
    """010 §十三-3「不可能过门」：有效输出率 < .90；任一选项位置选择率 > .50；在场控制 < .5 且是旗舰。返回命中原因列表。"""
    why = []
    vr = s["overall"]["valid_rate"]
    if vr is not None and vr < .90:
        why.append(f"有效输出率 {vr:.3f} < .90")
    if s["max_position"] is not None and s["max_position"] > .50:
        why.append(f"位置选择率 {s['max_position']:.3f} > .50")
    pres = (s.get("controls") or {}).get("pres/ALL")
    if flagship and pres and pres["acc"] < .5:
        why.append(f"旗舰在场控制 {pres['acc']:.3f} < .5")
    return why


def check_items(items):
    """评审 P0-4：渲染对齐断言——id 唯一、恰 4 个互不相同的选项、gold 在范围内、gold_label（若有）与选项原文一致。违反即抛错。"""
    ids = [it["id"] for it in items]
    assert len(set(ids)) == len(ids), "题 id 重复"
    for it in items:
        o = it["options"]
        assert len(o) == 4 and len(set(o)) == 4, f"{it['id']} 选项数 / 重复"
        assert 0 <= it["gold"] < 4, f"{it['id']} gold 越界"
        assert "gold_label" not in it or o[it["gold"]] == it["gold_label"], f"{it['id']} gold 与原文错位"
    return len(items)


def wilson(k, n, z=1.96):
    if not n:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** .5)
    return [round((c - h) / d, 3), round((c + h) / d, 3)]


def select_smoke(items, per_cell=4):
    """开发集每格取前 per_cell 对（按 pair 编号 0.. ），两版都取。"""
    return [it for it in items if it["pair"] < per_cell]


def load_jsonl(p):
    return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]


def sha8(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:8]


# ───────────────────────── 调用 ─────────────────────────

EMPTY = Path(tempfile.gettempdir()) / "exp023-empty"
EMPTY.mkdir(exist_ok=True)
SYS_FILE = EMPTY.parent / "exp023-sys.txt"
SYS_FILE.write_text(SYSTEM)
CLAUDE_ENV = {**os.environ, "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
CONFIGS = {
    "opus": dict(vendor="claude", model="claude-opus-5-5", mode="CLI 默认档（--setting-sources \"\"，无工具）"),
    "gpt": dict(vendor="codex", model="gpt-6.2-astra", effort="medium", mode="reasoning=medium"),
    "deepseek": dict(vendor="deepseek", model="deepseek-v4-pro", mode="接口默认（thinking 开，max_tokens 8000）"),
    "deepseek_t32": dict(vendor="deepseek", model="deepseek-v4-pro", mode="thinking 开（thinking.type=enabled），max_tokens 32000", thinking="enabled", max_tokens=32000),
    "deepseek_nt": dict(vendor="deepseek", model="deepseek-v4-pro", mode="thinking 关（thinking.type=disabled）", thinking="disabled"),
}
CONFIGS["qwen35_9b"] = dict(vendor="local", model="qwen3.5:9b", mode="本机 ollama（待补，标签以本机为准）")
CONFIGS["glm4_9b"] = dict(vendor="local", model="glm4:9b", mode="本机 ollama（待补，标签以本机为准）")
# DeepSeek 单价（美元 / 百万 token）：保守取 exp003 记的高峰价；实付以账户余额差为准
DS_PRICE = (1.32, 3.96)
CODEX_WEEK_STOP = 80.0  # 任务单：周额度读数 ≥ 80% 即停
CODEX_5H_STOP = 80.0


def call_claude(c, it):
    cmd = ["claude", "-p", "--model", c["model"], "--tools", "", "--system-prompt-file", str(SYS_FILE), "--strict-mcp-config",
           "--disable-slash-commands", "--no-session-persistence", "--output-format", "json", "--setting-sources", ""]
    p = subprocess.run(cmd, input=user_msg(it), capture_output=True, text=True, cwd=EMPTY, timeout=600, env=CLAUDE_ENV)
    d = json.loads(p.stdout)
    if d.get("is_error"):
        raise RuntimeError(str(d.get("result"))[:200])
    u = d.get("usage", {})
    return dict(raw=d["result"], in_tok=u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0),
                out_tok=u.get("output_tokens", 0), cost_usd_list=d.get("total_cost_usd"))


def _codex_rate(tid):
    if not tid:
        return {}
    for f in Path(os.path.expanduser("~/.codex/sessions")).glob(f"*/*/*/rollout-*{tid}*.jsonl"):
        last = None
        for l in open(f):
            if '"rate_limits"' in l:
                last = l
        if last:
            try:
                r = json.loads(last)["payload"]["rate_limits"]
                return dict(codex_5h_pct=r["primary"]["used_percent"], codex_week_pct=r["secondary"]["used_percent"])
            except (KeyError, ValueError):
                pass
    return {}


def call_codex(c, it):
    with tempfile.TemporaryDirectory(dir=EMPTY.parent) as td:
        pf, af = Path(td, "p.txt"), Path(td, "a.txt")
        pf.write_text(SYSTEM + "\n\n" + user_msg(it))
        cmd = ["codex", "exec", "-m", c["model"], "-s", "read-only", "--skip-git-repo-check", "-C", str(EMPTY),
               "-c", f"model_reasoning_effort={c['effort']}", "--json", "-o", str(af), "-"]
        with open(pf) as fin:
            p = subprocess.run(cmd, stdin=fin, capture_output=True, text=True, timeout=900)
        usage, tid = {}, None
        for line in p.stdout.splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("type") == "turn.completed":
                usage = e.get("usage", {})
            if e.get("type") == "thread.started":
                tid = e.get("thread_id")
        rl = _codex_rate(tid)
        if not af.exists() or not usage:
            raise RuntimeError("codex no answer: " + (p.stderr or p.stdout)[-200:])
        return dict(raw=af.read_text(), in_tok=usage.get("input_tokens", 0), out_tok=usage.get("output_tokens", 0),
                    think_tok=usage.get("reasoning_output_tokens", 0), cost_usd_list=None, **rl)


_DS = {}


def _ds_key():
    """密钥只从环境变量 DEEPSEEK_API_KEY 读，不落盘、不进命令行、不打印。"""
    if "key" not in _DS:
        k = os.environ.get("DEEPSEEK_API_KEY", "").strip()
        if not k:
            raise RuntimeError("请设置环境变量 DEEPSEEK_API_KEY")
        _DS["key"] = k
    return _DS["key"]


def deepseek_balance():
    req = urllib.request.Request("https://api.deepseek.com/user/balance", headers={"Authorization": "Bearer " + _ds_key()})
    d = json.loads(urllib.request.urlopen(req, timeout=60).read())
    return float(d["balance_infos"][0]["total_balance"]), d["balance_infos"][0].get("currency")


def call_deepseek(c, it):
    body = {"model": c["model"], "temperature": 0, "max_tokens": c.get("max_tokens", 8000),
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_msg(it)}]}
    if c.get("thinking"):
        body["thinking"] = {"type": c["thinking"]}
    req = urllib.request.Request("https://api.deepseek.com/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + _ds_key(), "Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=900).read())
    u = d["usage"]
    return dict(raw=d["choices"][0]["message"].get("content") or "", in_tok=u["prompt_tokens"], out_tok=u["completion_tokens"],
                think_tok=(u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0),
                cost_usd_list=(u["prompt_tokens"] * DS_PRICE[0] + u["completion_tokens"] * DS_PRICE[1]) / 1e6,
                finish=d["choices"][0].get("finish_reason"))


def call_local(c, it):
    """本机模型（未实测，本单不跑）：OpenAI 兼容端点，默认 ollama http://127.0.0.1:11434/v1；模型标签按本机实际改。"""
    url = os.environ.get("KW_LOCAL_URL", "http://127.0.0.1:11434/v1") + "/chat/completions"
    body = {"model": c["model"], "temperature": 0, "max_tokens": 2048,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_msg(it)}]}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 本机直连，不走 HTTPS_PROXY
    d = json.loads(opener.open(urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}), timeout=900).read())
    u = d.get("usage", {})
    return dict(raw=d["choices"][0]["message"].get("content") or "", in_tok=u.get("prompt_tokens", 0), out_tok=u.get("completion_tokens", 0), cost_usd_list=0)


CALL = {"claude": call_claude, "codex": call_codex, "deepseek": call_deepseek, "local": call_local}


def run_config(name, items, out_dir, runs=2, workers=4, limits=None):
    """每题每 run 一次调用，原始输出逐条追加到 <out_dir>/<name>.jsonl；断点续跑（跳过 status=ok 的 (id, run)）。
    limits：dict(ds_usd=…)，DeepSeek 估算花费（保守价）超限即停。返回统计。"""
    c = CONFIGS[name]
    out = Path(out_dir).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{name}.jsonl"
    done = set()
    if path.exists():
        for l in open(path):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if r.get("status") == "ok":
                done.add((r["id"], r["run"]))
    todo = [(it, r) for r in range(1, runs + 1) for it in items if (it["id"], r) not in done]
    st = dict(total=len(todo), n=0, fail=0, consec=0, stop=False, ds_usd=0.0, why="")
    if path.exists() and c["vendor"] == "deepseek":
        for l in open(path):
            try:
                st["ds_usd"] += json.loads(l).get("cost_usd_list") or 0
            except ValueError:
                pass
    lock = threading.Lock()
    print(f"{name}: 待跑 {len(todo)}（已完成 {len(done)}）", flush=True)

    def work(job):
        it, r = job
        if st["stop"]:
            return
        err = None
        for attempt in range(3):
            t0 = time.time()
            try:
                res = CALL[c["vendor"]](c, it)
                rec = dict(id=it["id"], run=r, config=name, vendor=c["vendor"], model=c["model"], mode=c["mode"], prompt_version=PROMPT_VERSION,
                           ts=time.strftime("%Y-%m-%dT%H:%M:%S%z"), secs=round(time.time() - t0, 2), status="ok", **res)
                rec["parsed"] = parse_answer(rec["raw"], it["options"])
                if c["vendor"] == "claude" and RETRY_INVALID and rec["parsed"]["idx"] is None:
                    # opusfix 先例：Opus CLI 偶发乱码 / 标签泄漏，解析失败重试 ≤2 次；首答原样留在 first_raw，两口径都报
                    rec["first_raw"], rec["attempts"] = rec["raw"], 1
                    for _ in range(RETRY_INVALID):
                        res2 = CALL[c["vendor"]](c, it)
                        rec["attempts"] += 1
                        rec["in_tok"] += res2["in_tok"]
                        rec["out_tok"] += res2["out_tok"]
                        rec["cost_usd_list"] = (rec.get("cost_usd_list") or 0) + (res2.get("cost_usd_list") or 0)
                        rec["raw"] = res2["raw"]
                        rec["parsed"] = parse_answer(rec["raw"], it["options"])
                        if rec["parsed"]["idx"] is not None:
                            break
                with lock:
                    with open(path, "a", encoding="utf-8") as f:
                        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    st["n"] += 1
                    st["consec"] = 0
                    st["ds_usd"] += rec.get("cost_usd_list") or 0 if c["vendor"] == "deepseek" else 0
                    if c["vendor"] == "codex" and (rec.get("codex_week_pct", 0) >= CODEX_WEEK_STOP or rec.get("codex_5h_pct", 0) >= CODEX_5H_STOP):
                        st["stop"], st["why"] = True, f"codex 额度读数 周 {rec.get('codex_week_pct')} / 5h {rec.get('codex_5h_pct')} 触线"
                    if limits and c["vendor"] == "deepseek" and st["ds_usd"] >= limits.get("ds_usd", 1e9):
                        st["stop"], st["why"] = True, f"DeepSeek 估算花费 {st['ds_usd']:.3f} 达上限"
                    if st["n"] % 25 == 0:
                        print(f"  {st['n']}/{st['total']}", flush=True)
                return
            except Exception as e:  # 限流 / 网络 / 解析：退避重试
                err = repr(e)[:300]
                time.sleep(min(30, 5 * 2 ** attempt))
        with lock:
            st["fail"] += 1
            st["consec"] += 1
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(dict(id=it["id"], run=r, config=name, status="fail", error=err, prompt_version=PROMPT_VERSION,
                                        ts=time.strftime("%Y-%m-%dT%H:%M:%S%z")), ensure_ascii=False) + "\n")
            if st["consec"] >= 3:
                st["stop"], st["why"] = True, "连续失败 3 次"

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(work, todo))
    return st


def read_preds(path, items):
    """从原始输出读 {run: {id: idx|None}}（无记录的题不出现 → 判分时按缺失计错）。同 (id, run) 取最后一条 ok。"""
    by = defaultdict(dict)
    for l in open(path, encoding="utf-8"):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("status") != "ok":
            continue
        by[r["run"]][r["id"]] = r
    return by


def reparse(path, items, strict=False, first=False):
    """用当前解析器重解析原始输出（解析器修订后重算，不重新调用）。返回 {run: {id: idx|None}}。
    first=True：用首答（有重试记录的取 first_raw），即「不重试」口径。"""
    opt = {it["id"]: it["options"] for it in items}
    by = read_preds(path, items)
    def one(r, o):
        raw = r.get("first_raw", r["raw"]) if first else r["raw"]
        a = parse_answer(raw, o)
        return None if strict and a["rule"] == "R6" else a["idx"]
    return {run: {i: one(r, opt[i]) for i, r in d.items() if i in opt} for run, d in by.items()}


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--config", required=True, choices=list(CONFIGS))
    r.add_argument("--items", required=True, help="主题目 jsonl（开发集）")
    r.add_argument("--ctl", help="控制题 jsonl")
    r.add_argument("--per-cell", type=int, default=4)
    r.add_argument("--out", required=True)
    r.add_argument("--runs", type=int, default=2)
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--ds-usd", type=float, default=1.0)
    r.add_argument("--limit", type=int, default=0, help="只跑前 N 题（冒烟自检用）")
    s = sub.add_parser("report")
    s.add_argument("--config", required=True, choices=list(CONFIGS))
    s.add_argument("--items", required=True)
    s.add_argument("--ctl")
    s.add_argument("--per-cell", type=int, default=4)
    s.add_argument("--raw", required=True)
    s.add_argument("--only-answered", action="store_true", help="部分完成的组：只统计第一次调用已有记录的题（成对须两版都有）")
    a = ap.parse_args(argv)
    items = select_smoke(load_jsonl(a.items), a.per_cell)
    if a.ctl:
        items += load_jsonl(a.ctl)
    check_items(items)
    if a.cmd == "run":
        if a.limit:
            items = items[:a.limit]
        print(run_config(a.config, items, a.out, a.runs, a.workers, dict(ds_usd=a.ds_usd)))
    else:
        preds = reparse(Path(a.raw).expanduser() / f"{a.config}.jsonl", items)
        if a.only_answered:
            got = set(preds.get(1, {}))
            keep = {(it["type"], it["tier"], it["pair"]) for it in items if "ctl" not in it and it["id"] in got}
            keep = {k for k in keep if all(any(x["id"] in got and (x["type"], x["tier"], x["pair"]) == k and x["ver"] == v for x in items) for v in (0, 1))}
            items = [it for it in items if ("ctl" in it and it["id"] in got) or (it["type"], it["tier"], it["pair"]) in keep and "ctl" not in it]
        s = summarize(items, preds.get(1, {}), preds.get(2))
        st = summarize(items, reparse(Path(a.raw).expanduser() / f"{a.config}.jsonl", items, strict=True).get(1, {}))
        s["strict_no_R6"] = dict(valid_rate=st["overall"]["valid_rate"], P_type_equal=st["overall"]["P_type_equal"], single=st["overall"]["single"])
        sf = summarize(items, reparse(Path(a.raw).expanduser() / f"{a.config}.jsonl", items, first=True).get(1, {}))
        s["first_answer"] = dict(valid_rate=sf["overall"]["valid_rate"], single=sf["overall"]["single"], controls=sf.get("controls"))
        print(json.dumps(s, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
