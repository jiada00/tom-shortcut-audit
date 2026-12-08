"""exp011 调用脚本（复制自 _build/order/run.py，只改：默认停线 5.5、只留 flash 配置、账与原始记录落 _build/trueorder/raw/）。原说明：exp010 调用脚本（改自 exp006 run.py）：读定稿题集 + 计划文件（有序组清单），按组预留→调用→结算，断点续跑；原始记录落 raw/<config><tag>.jsonl。
用法：uv run --no-project python _build/trueorder/run.py --config flash --items items.jsonl --plan plan_<config>.json [--tag _smoke] [--workers 4]
  计划文件：{"groups":[{"gid":..., "keys":[题 key...], "need_after":0.0}, ...]}，顺序即优先级（受保护套餐在前，套内主问与控制已交错）。
隔离：flash = deepseek-flash（OpenAI 兼容代理，temperature 0，max_tokens 上限）；opus = claude -p claude-opus-5-5，--setting-sources ""、两个 DISABLE 环境变量、空目录、
      系统提示走 --append-system-prompt-file、用户内容走标准输入——提示正文不进命令行。
预算：本实验账 _build/trueorder/raw/budget.jsonl；停线 STOP 默认 5.5（任务单 $6 含冒烟与评审）。本单只跑 flash。
"""
import argparse, json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1] / "engine"))
from slab_engine.implicit_budget import Budget
from slab_engine import implicit_runner as RN
import prompt4; prompt4.install()  # 4 选项提示词与解析（coordinating agent 批方案 A）

CONFIGS = {
    "flash": dict(vendor="deepseek", model="deepseek-flash", cap=0.02, max_tokens=12000),
}
DS_PRICE = (0.44, 1.32)  # $/M 输入, 输出（list 价）
EMPTY = Path(tempfile.gettempdir()) / "order-empty"; EMPTY.mkdir(exist_ok=True)
ENV = {**os.environ, "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
_kp = None


def make_call(cfg):
    if cfg["vendor"] == "claude":
        sysfile = EMPTY / "system.txt"
        def call(system, user):
            sysfile.write_text(system)
            cmd = ["claude", "-p", "--model", cfg["model"], "--tools", "", "--strict-mcp-config", "--disable-slash-commands",
                   "--no-session-persistence", "--output-format", "json", "--setting-sources", "",
                   "--append-system-prompt-file", str(sysfile)]
            try:
                p = subprocess.run(cmd, input=user, capture_output=True, text=True, cwd=EMPTY, timeout=300, env=ENV)
            except subprocess.TimeoutExpired as e:
                raise TimeoutError("claude -p 超时") from e
            d = json.loads(p.stdout)
            if d.get("is_error"):
                raise RuntimeError("claude error: " + str(d.get("result"))[:200])
            u = d.get("usage", {})
            return dict(text=d["result"], cost=d.get("total_cost_usd") or 0.0,
                        in_tok=u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0),
                        out_tok=u.get("output_tokens", 0))
        return call

    def call(system, user):
        global _kp
        if _kp is None:
            _kp = {"base": os.environ["TOMAUDIT_LLM_BASE_URL"], "key": os.environ["TOMAUDIT_LLM_API_KEY"]}
        body = {"model": cfg["model"], "temperature": 0, "max_tokens": cfg["max_tokens"],
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        req = urllib.request.Request(f"{_kp['base']}/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Authorization": "Bearer " + _kp["key"], "Content-Type": "application/json"})
        try:
            d = json.loads(urllib.request.urlopen(req, timeout=300).read())
        except (socket.timeout, TimeoutError) as e:
            raise TimeoutError("deepseek 超时") from e
        u = d["usage"]
        return dict(text=d["choices"][0]["message"].get("content") or "", in_tok=u["prompt_tokens"], out_tok=u["completion_tokens"],
                    cost=(u["prompt_tokens"] * DS_PRICE[0] + u["completion_tokens"] * DS_PRICE[1]) / 1e6)
    return call


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True, choices=CONFIGS)
    ap.add_argument("--items", required=True); ap.add_argument("--plan", required=True)
    ap.add_argument("--out", default=str(HERE / "raw")); ap.add_argument("--tag", default="")
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--stop", type=float, default=5.5)
    a = ap.parse_args()
    cfg = CONFIGS[a.config]; out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    raw = out / f"{a.config}{a.tag}.jsonl"
    items = {i["key"]: i for i in map(json.loads, open(a.items))}
    plan = json.load(open(a.plan))["groups"]
    bud = Budget(a.stop, out / "budget.jsonl")
    if bud.unsettled():
        # 上次崩溃留下的开放预留：按各自 raw 结算，在途一次进 limbo
        RN.recover(bud, [f for f in out.glob("*.jsonl") if f.name != "budget.jsonl"], cfg["cap"])
    print(f"{a.config}: groups {len(plan)}; committed ${bud.committed():.3f} (limbo ${bud.limbo:.3f}) / stop ${a.stop}", flush=True)
    call = make_call(cfg); lock = threading.Lock(); st = {"refused": 0, "ok": 0, "skipped": 0}
    def work(g):
        grp = [items[k] for k in g["keys"]]
        r = RN.run_group(g["gid"], grp, call, bud, raw, cfg["cap"], lock, need_after=g.get("need_after", 0.0), config=a.config)
        with lock:
            st[r] += 1
            if r == "refused":
                print("预算不够整组，拒开:", g["gid"], f"committed ${bud.committed():.3f}", flush=True)
    # 有序提交；一旦有组被拒，后续组按序仍尝试（较小的组可能装得下），但受保护套餐在前
    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(work, plan))
    print("done", a.config, st, f"committed ${bud.committed():.3f}", flush=True)

if __name__ == "__main__":
    main()
