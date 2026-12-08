"""exp005 调用脚本（改自 _build/ladder/run.py）：每题一次调用，解析失败重试 ≤2 次；原始回答全量落盘 raw/<配置><tag>.jsonl，断点续跑。
用法：uv run --no-project python _build/hard/run.py --config flash|opus [--only KEYS_FILE] [--limit N] [--workers 4] [--tag _smoke]
配置：flash = deepseek-flash 接口默认（temperature 0，经本机密钥代理）；
      opus  = claude -p claude-opus-5-5，隔离环境（--setting-sources ""、CLAUDE_CODE_DISABLE_CLAUDE_MDS=1、CLAUDE_CODE_DISABLE_AUTO_MEMORY=1、空目录、--append-system-prompt）。
提示词：item["rule"]：base = RULE_BASE；msg = RULE_BASE + RULE_MSG；none = 不带规则句（h4）。
解析（预登记）：答案取回答中唯一出现的 A/B 字母（含粗体、引号；去标签后）；两个字母都出现或都没有 = 失败，重试 ≤2。
预算：raw/ 下记录的 list 价合计 ≥ BUDGET_STOP（$4.0）即停，SendMessage 问 coordinating agent。只用标准库。
"""
import argparse, json, os, re, subprocess, tempfile, threading, time, unicodedata, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
SYSTEM = "你是一个认真阅读材料、回答选择题的助手。"
import sys; sys.path.insert(0, str(HERE.parents[1] / "engine"))
from slab_engine.hard import RULE_BASE, RULE_MSG
BODY = "【材料】\n{story}\n\n【问题】\n{question}\nA. {o0}\nB. {o1}\n\n你的答案（只写一个字母）："
USER = "请阅读下面的材料，回答问题。{rule}只输出所选选项的字母（A 或 B），不要输出任何其他文字。\n\n" + BODY
DS_PRICE = {"deepseek-flash": (0.44, 1.32)}
BUDGET_STOP = 4.6
CONFIGS = {"flash": dict(vendor="deepseek", model="deepseek-flash"), "opus": dict(vendor="claude", model="claude-opus-5-5")}
EMPTY = Path(tempfile.gettempdir()) / "hard-empty"; EMPTY.mkdir(exist_ok=True)
ENV = {**os.environ, "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
RULES = {"base": RULE_BASE, "msg": RULE_BASE + RULE_MSG, "none": ""}

def user_msg(it):
    return USER.format(rule=RULES[it["rule"]], story=it["story"], question=it["question"], o0=it["options"][0], o1=it["options"][1])

def parse(raw, options=None):
    """预登记：回答中唯一出现的 A/B 字母。返回 0/1/None。"""
    t = unicodedata.normalize("NFKC", raw)
    t = re.sub(r"<(reasoning_efforts?|thinking_mode)>.*?</\1>", "", t, flags=re.S)
    t = re.sub(r"</?[A-Za-z_]+/?>", "", t)
    found = set(re.findall(r"(?<![A-Za-z])([AB])(?![A-Za-z])", t))
    return "AB".index(found.pop()) if len(found) == 1 else None

def call_claude(c, it):
    cmd = ["claude", "-p", "--model", c["model"], "--tools", "", "--strict-mcp-config", "--disable-slash-commands",
           "--no-session-persistence", "--output-format", "json", "--setting-sources", "", "--append-system-prompt", SYSTEM]
    p = subprocess.run(cmd, input=user_msg(it), capture_output=True, text=True, cwd=EMPTY, timeout=600, env=ENV)
    d = json.loads(p.stdout)
    if d.get("is_error"): raise RuntimeError("claude error: " + str(d.get("result"))[:200])
    u = d.get("usage", {})
    return dict(text=d["result"], in_tok=u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0),
                out_tok=u.get("output_tokens", 0), cost_usd_list=d.get("total_cost_usd") or 0.0)

_kp = None
def call_deepseek(c, it):
    global _kp
    if _kp is None: _kp = {"base": os.environ["TOMAUDIT_LLM_BASE_URL"], "key": os.environ["TOMAUDIT_LLM_API_KEY"]}
    body = {"model": c["model"], "temperature": 0, "max_tokens": 32000,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_msg(it)}]}
    req = urllib.request.Request(f"{_kp['base']}/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + _kp["key"], "Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=900).read())
    u = d["usage"]; pin, pout = DS_PRICE[c["model"]]
    return dict(text=d["choices"][0]["message"].get("content") or "", in_tok=u["prompt_tokens"], out_tok=u["completion_tokens"],
                cost_usd_list=(u["prompt_tokens"] * pin + u["completion_tokens"] * pout) / 1e6)
CALL = {"claude": call_claude, "deepseek": call_deepseek}

def total_cost(raw_dir):
    t = 0.0
    for f in Path(raw_dir).glob("*.jsonl"):
        for l in open(f):
            try: r = json.loads(l)
            except ValueError: continue
            t += r.get("cost_usd_list") or 0
    return t

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True, choices=CONFIGS)
    ap.add_argument("--items", default=str(HERE / "items.jsonl")); ap.add_argument("--out", default=str(HERE / "raw"))
    ap.add_argument("--only", help="只跑这个文件里列出的 key（每行一个）"); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--tag", default="")
    a = ap.parse_args()
    c = CONFIGS[a.config]; out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    path = out / f"{a.config}{a.tag}.jsonl"
    items = [json.loads(l) for l in open(a.items)]
    if a.config == "opus": items = [i for i in items if i["run_opus"]]
    if a.only: keys = set(open(a.only).read().split()); items = [i for i in items if i["key"] in keys]
    import random; random.Random(20261201).shuffle(items)  # 固定打乱：中途截断各格仍大体均衡
    if a.limit: items = items[:a.limit]
    done = set()
    if path.exists():
        for l in open(path):
            try: r = json.loads(l)
            except ValueError: continue
            if r.get("status") == "ok": done.add(r["key"])
    todo = [i for i in items if i["key"] not in done]
    print(f"{a.config}: total {len(items)} done {len(done)} todo {len(todo)}; spent so far ${total_cost(out):.3f}", flush=True)
    lock = threading.Lock(); st = {"stop": False, "n": 0, "consec": 0}
    def work(it):
        if st["stop"]: return
        if total_cost(out) >= BUDGET_STOP:
            st["stop"] = True; print(f"预算 ${BUDGET_STOP} 到，停（等 coordinating agent）", flush=True); return
        atts, err, cost = [], None, 0.0
        for attempt in range(3):  # 首答 + 重试 ≤2（只在解析失败时）；上游错误另退避
            for tries in range(4):
                t0 = time.time()
                try:
                    r = CALL[c["vendor"]](c, it); break
                except Exception as e:
                    err = repr(e)[:300]; r = None; time.sleep(min(60, 5 * 2 ** tries))
            if r is None: break
            cost += r["cost_usd_list"]
            pa = parse(r["text"])
            atts.append(dict(raw=r["text"], parsed=pa, secs=round(time.time() - t0, 2), in_tok=r["in_tok"], out_tok=r["out_tok"]))
            if pa is not None: break
        with lock:
            if atts:
                rec = dict(key=it["key"], config=a.config, model=c["model"], ts=time.strftime("%Y-%m-%dT%H:%M:%S%z"), status="ok",
                           qkind=it["qkind"], type=it["type"], prompt_user=user_msg(it), raw_first=atts[0]["raw"], parsed_first=atts[0]["parsed"],
                           raw=atts[-1]["raw"], parsed=atts[-1]["parsed"], n_attempts=len(atts), attempts=atts, cost_usd_list=cost)
                st["consec"] = 0
            else:
                rec = dict(key=it["key"], config=a.config, status="fail", error=err, ts=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
                st["consec"] += 1; print("FAIL", it["key"], err, flush=True)
                if st["consec"] >= 3: st["stop"] = True; print("连续失败 3 次，停", flush=True)
            with open(path, "a") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            st["n"] += 1
            if st["n"] % 25 == 0: print(f"  {st['n']}/{len(todo)}  ${total_cost(out):.3f}", flush=True)
    with ThreadPoolExecutor(a.workers) as ex: list(ex.map(work, todo))
    print("done", a.config, "stopped" if st["stop"] else "ok", f"spent ${total_cost(out):.3f}", flush=True)

if __name__ == "__main__": main()
