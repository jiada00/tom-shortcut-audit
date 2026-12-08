"""天花板 200 题（kw-p1，know_eval 同提示/同解析），本机 4B（基座或挂适配器），全开思考、上限 16000、贪心、每题一次不重试。
（16k 缩量版，12-08：上限 16000、子集 ceiling4b_ids50.json、可复用 32k 旧跑结果。）用法：ceiling4b.py <名字> <b0|适配器目录> <输出目录> [--sample N]（--sample N 等距取 N 题估时，写 <名字>_smoke.jsonl）
输出 <输出目录>/<名字>.jsonl：know_eval 同格式一行一题 {id,run,config,status,raw,parsed,finish,out_tok,secs,...}；断点续跑；
raw 前面补回 "<think>\\n"（生成提示已含它），所以顶到上限、思考没收尾的输出会被解析器判无效（算错）。"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ENG = _os.path.join(_TA_ROOT, "engine"); sys.path.insert(0, ENG)
import mlx_patch  # noqa
from slab_engine import know_eval as ke
from mlx_lm import load, stream_generate
from mlx_lm.sample_utils import make_sampler
CAP = 16000
name, src, outdir = sys.argv[1:4]
sample = int(sys.argv[sys.argv.index("--sample") + 1]) if "--sample" in sys.argv else 0
ITEMS = _os.path.join(_TA_CACHE, "exp023/ceiling/items.jsonl")
items = ke.select_smoke(ke.load_jsonl(ITEMS), 20)
assert len(items) == 200, len(items)
SUB = os.path.join(HERE, 'ceiling4b_ids.json')
if '--sub50' in sys.argv:
    keep = set(json.load(open(os.path.join(HERE, 'ceiling4b_ids50.json')))); items = [i for i in items if i['id'] in keep]; assert len(items) == 50
elif '--sub100' in sys.argv:  # 12-07 缩量：每格随机 10 对（种子 20261207）两版都取，共 100 题，两臂同一批
    keep = set(json.load(open(SUB))); items = [i for i in items if i['id'] in keep]; assert len(items) == 100
if sample:
    items = items[::len(items) // sample][:sample]
outdir = os.path.expanduser(outdir); os.makedirs(outdir, exist_ok=True)
path = os.path.join(outdir, name + ("_smoke" if sample else "") + ".jsonl")
done = set()
if os.path.exists(path):
    for l in open(path):
        try: r = json.loads(l)
        except ValueError: continue
        if r.get("status") == "ok": done.add(r["id"])
# 复用 32k 旧跑（贪心确定性：出 stop 且 ≤CAP 的与 16k 上限下完全相同；>CAP 的在 16k 上限下必被截断=无效）
OLD = os.path.join(outdir, 'old32k_' + name + '.jsonl')
if os.path.exists(OLD):
    for l in open(OLD):
        try: r = json.loads(l)
        except ValueError: continue
        if r.get('status') != 'ok' or r['id'] in done or r['id'] not in {i['id'] for i in items}: continue
        if r['finish'] == 'stop' and r['out_tok'] <= CAP: r['reused_from'] = 'old32k'
        elif r['out_tok'] > CAP: r.update(raw='<think>\n', out_tok=CAP, finish='length', reused_from='old32k(>16k, 截断)'); r['parsed'] = ke.parse_answer(r['raw'], [])
        else: continue
        with open(path, 'a', encoding='utf-8') as f: f.write(json.dumps(r, ensure_ascii=False) + '\n')
        done.add(r['id'])
M = _os.path.join(_TA_CACHE, "models/Qwen3.5-4B")
model, tk = load(M, adapter_path=None if src == "b0" else os.path.expanduser(src))
sam = make_sampler(temp=0.0)
for it in items:
    if it["id"] in done: continue
    msgs = [{"role": "system", "content": ke.SYSTEM}, {"role": "user", "content": ke.user_msg(it)}]
    p = tk.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False, enable_thinking=True)
    assert p.rstrip().endswith("<think>"), p[-40:]
    t0 = time.time(); txt = ""; ntok = 0; fin = None
    for r in stream_generate(model, tk, prompt=p, max_tokens=CAP, sampler=sam):
        txt += r.text; ntok = r.generation_tokens; fin = r.finish_reason
    raw = "<think>\n" + txt
    rec = dict(id=it["id"], run=1, config=name, vendor="mlx-local", model="Qwen3.5-4B" + ("" if src == "b0" else "+" + os.path.basename(os.path.dirname(os.path.expanduser(src)) if os.path.isfile(src) else src)),
               mode="本机 mlx-lm 0.32.2，enable_thinking，temperature 0，上限 16000", prompt_version=ke.PROMPT_VERSION,
               ts=time.strftime("%Y-%m-%dT%H:%M:%S%z"), secs=round(time.time() - t0, 1), status="ok", raw=raw, out_tok=ntok, finish=fin, cost_usd_list=0)
    rec["parsed"] = ke.parse_answer(raw, it["options"])
    with open(path, "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"{it['id']} tok={ntok} secs={rec['secs']} tps={ntok/max(rec['secs'],1e-9):.1f} fin={fin} idx={rec['parsed']['idx']}", flush=True)
