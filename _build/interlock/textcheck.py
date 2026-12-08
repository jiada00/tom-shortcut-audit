"""exp017 · 认证：从**文本**反解事件规格，在 delcheck（core.py 的读时取值）上重算金标，与生成器金标比对；
并核 I6（A/B 只差同一句里两个人名对调）。不读生成器存的 specs 来算金标；只在最后把反解结果与 specs 对照报告。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import core as C  # noqa: E402
import tpl as T  # noqa: E402

SENT_RE = re.compile(r"^(?:回头说)?第(\d+)日，(.*)。$")
ALIAS_INV = {v: k for k, v in T.ALIAS.items()}


def _sigma_pats(cast):
    nm = "(" + "|".join(map(re.escape, cast)) + ")"
    out = []
    for shape, phs in T.SIGMA_PH.items():
        for ph in phs:
            rx = re.escape(ph).replace(re.escape("{a}"), nm).replace(re.escape("{b}"), nm)
            out.append((shape, re.compile("^" + rx + "$")))
    return out


def parse_value(V, cast):
    if V in T.ALIAS:
        return dict(v=V)
    if V in ALIAS_INV:
        return dict(v=ALIAS_INV[V])
    for shape, rx in _sigma_pats(cast):
        m = rx.match(V)
        if m:
            return dict(v=None, sigma=[m.group(1)] if shape == "single" else [m.group(1), m.group(2)])
    return None


def _tpl_regex(t, cast):
    nm = "(?:" + "|".join(map(re.escape, cast)) + ")"
    seen = set()
    out, pos = "", 0
    for m in re.finditer(r"\{(\w+)\}", t):
        out += re.escape(t[pos:m.start()])
        k = m.group(1)
        if k in seen:
            out += f"(?P={k})"
        else:
            seen.add(k)
            if k in ("V", "O"):
                out += f"(?P<{k}>.+?)"
            elif k == "g":
                out += f"(?P<g>{nm}(?:、{nm})*)"
            else:
                out += f"(?P<{k}>{nm})"
        pos = m.end()
    out += re.escape(t[pos:])
    return re.compile("^" + out + "$")


def parse_sentence(body, cast):
    hits = []
    for key, Tk in T.TPL.items():
        kind = {"report2": "report", "ont1": "ont"}.get(key, key)
        for main in Tk["main"]:
            variants = [(main, None)] + [(main + suf, role) for role, suf in Tk["extra"].items()]
            for t, _ in variants:
                m = _tpl_regex(t, cast).match(body)
                if not m:
                    continue
                g = m.groupdict()
                pv = parse_value(g["V"], cast)
                if pv is None:
                    continue
                roles = {k: v for k, v in g.items() if k not in ("V", "O", "a", "b")}
                if kind == "ont":
                    roles["g"] = roles["g"].split("、")
                spec = dict(kind=kind, roles=roles, v=pv["v"])
                if "sigma" in pv:
                    spec["sigma"] = pv["sigma"]
                if kind == "letter":
                    o = g["O"]
                    spec["orig"] = ALIAS_INV.get(o, o)
                    if spec["orig"] not in T.ALIAS:
                        continue
                if kind == "report":
                    spec["about"] = [g["a"]] + ([g["b"]] if g.get("b") else [])
                hits.append(spec)
    # 去重（同一读法由不同变体命中）
    uniq = []
    for h in hits:
        if h not in uniq:
            uniq.append(h)
    return uniq


def parse_story(story, question):
    lines = story.split("\n")
    cast = next(l for l in lines if l.startswith("人物："))[3:].rstrip("。").split("、")
    sents = []
    for l in lines:
        m = SENT_RE.match(l)
        if m:
            sents.append((int(m.group(1)), m.group(2)))
    specs, errs = [], []
    for day, body in sorted(sents, key=lambda x: x[0]):
        ps = parse_sentence(body, cast)
        if len(ps) != 1:
            errs.append((day, body, len(ps)))
            continue
        s = ps[0]
        s["t"] = day
        specs.append(s)
    for i, s in enumerate(specs):
        s["id"] = f"e{i + 1}"
    qm = re.match(r"^到第(\d+)日为止，(.*)碰头的地方是哪儿？$", question)
    chain = [x for x in qm.group(2).split("以为") if x]
    return specs, chain, errs


def certify(rec):
    """返回 dict：每版 gold 是否一致、反解错误、I6。"""
    out = {}
    for tag in ("A", "B"):
        it = rec[tag]
        specs, chain, errs = parse_story(it["story"], it["question"])
        g = C.gold(specs, chain) if not errs else None
        same_specs = (not errs) and [
            {k: s.get(k) for k in ("kind", "roles", "v", "sigma", "orig", "about")} for s in specs] == [
            {k: (s.get(k) if k != "roles" else {r: (x if not isinstance(x, list) or r == "g" else x)
                                                  for r, x in s["roles"].items()})
             for k in ("kind", "roles", "v", "sigma", "orig", "about")} for s in it["specs"]]
        out[tag] = dict(gold_text=g, gold_ok=(g == it["gold"]), parse_errs=errs, chain_ok=(chain == rec["chain"]),
                        specs_match=bool(same_specs))
    # I6
    sa, sb = rec["A"]["sentences"], rec["B"]["sentences"]
    diff = [i for i, (x, y) in enumerate(zip(sa, sb)) if x != y]
    i6 = len(sa) == len(sb) and len(diff) == 1 and rec["A"]["question"] == rec["B"]["question"] \
        and rec["A"]["options"] == rec["B"]["options"]
    swap = None
    if i6:
        x, y = sa[diff[0]], sb[diff[0]]
        cast = rec["meta"]["names"]
        for a in cast:
            for b in cast:
                if a < b and a in x and b in x:
                    z = x.replace(a, "\0").replace(b, a).replace("\0", b)
                    if z == y:
                        swap = [a, b]
        i6 = swap is not None
    out["I6"] = i6
    out["swap"] = swap
    out["ok"] = out["A"]["gold_ok"] and out["B"]["gold_ok"] and i6 and not out["A"]["parse_errs"] \
        and not out["B"]["parse_errs"] and out["A"]["chain_ok"] and out["B"]["chain_ok"] \
        and rec["A"]["gold"] != rec["B"]["gold"]
    return out


if __name__ == "__main__":
    import json
    bad = 0
    R = [json.loads(l) for l in open(sys.argv[1])]
    for r in R:
        if r.get("failed"):
            continue
        c = certify(r)
        if not c["ok"] or not c["A"]["specs_match"] or not c["B"]["specs_match"]:
            bad += 1
            print(r["pair_id"], c)
    print(f"{len(R)} pairs, bad={bad}")
