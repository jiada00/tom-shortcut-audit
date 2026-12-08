"""A4 不占锁检查：只载 tokenizer，核字母单 token、渲染一条提示（看思考是否关闭、生成前缀是什么）。"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__import__("os").environ.get("TOMAUDIT_ROOT", ".")) / "_build" / "fprint"))
import run_model as RM
from transformers import AutoTokenizer
m = Path(sys.argv[1]).expanduser(); tok = AutoTokenizer.from_pretrained(str(m))
for L in RM.LETTERS:
    print(L, tok.encode(L, add_special_tokens=False), tok.encode(" " + L, add_special_tokens=False))
it = json.loads(open(sys.argv[2]).readline())
for think in (False, True):
    s = RM.render(tok, False, it, think)
    print(f"--- think={think} 末 200 字符 ---"); print(repr(s[-200:]))
print("--- 开头 300 字符 ---"); print(repr(RM.render(tok, False, it, False)[:300]))
