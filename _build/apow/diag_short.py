"""诊断：SHORT 在 il:n4 / lb:next2 / lk:k1 为什么「看不清」——f=1,N=16 时的判词分布与平均 Δ。"""
import os as _os
_TA_ROOT = _os.environ.get("TOMAUDIT_ROOT", _os.getcwd())
_TA_CACHE = _os.path.expanduser(_os.environ.get("TOMAUDIT_CACHE", "~/.cache/tomaudit"))
import sys, collections, numpy as np
sys.path.insert(0, _os.path.join(_TA_ROOT, "_build/apow"))
import apow_sim as S
S._init()
for key in ["il:n4", "lb:next2", "lk:k1", "il:n3"]:
    cs = S.build(key); rng = np.random.default_rng(1)
    ok, arr = cs.pl["SHORT"]
    T, Sx, X = cs.comp(np.where(ok[:, None], arr, cs.b0c))
    print(key, "sc", cs.sc, "植入后无噪声 S率", Sx.mean().round(3), "B0 S率", cs.SB.mean().round(3), "dn", cs.dn, "dB", cs.dB)
    cnt = collections.Counter(); N = 16
    TBt = tuple(np.tile(x, N) for x in (cs.TB, cs.SB, cs.XB))
    for _ in range(40):
        sh = cs.shared("SHORT", N, rng)
        lab, a, b, _, _ = S.verdict_of([cs.copy(1.0, sh, rng) for _ in range(3)], TBt, rng, cs.comp)
        cnt[lab] += 1
    print("   f=1,N=16 判词", dict(cnt), "dT", round(a, 3), "dS", round(b, 3))
