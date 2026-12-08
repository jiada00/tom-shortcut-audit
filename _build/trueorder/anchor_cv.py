"""锚点族「先挑后验」判定（coordinating agent 条件 1；看到 3 阶预检数据后定，见 readme 十三）。
锚点族约 1.5k 条规则在少数对上取最大值，必然有规则碰巧高分（多重比较），所以不直接看全集最大值，而看：
  在一半对上挑出均值最高的锚点规则 → 在另一半上算它的期望成对分（2 折互换取均值；重复 R 次随机对半切分取均值）= 留出分 T。
零假设：每对的两版金标换成该故事 4 个存放处里随机的两个不同处，同法算 T，重复 B 次，取 95% 分位 Q95。
判定：T > Q95 且 T > .25 → 锚点族在该阶构成真捷径（不过）；否则过。另给最终集用法：--select A.json --validate B.json（挑选集与锁定留出）。
锚点规则全部与选项顺序无关，单版分 = 答中 1 / 答 None 1/4 / 答错 0，成对分 = 两版之积。
用法：python anchor_cv.py samples.json [R=50] [B=1000] [out.json]"""
import sys, json, random
import rules_anchor, replay

def answers(S):
    fam = rules_anchor.family()
    names = sorted(fam)
    A = [[(fam[k](s["x"]["story"], s["chain"], None), fam[k](s["y"]["story"], s["chain"], None)) for s in S] for k in names]
    return names, A

def sv(a, g):
    return 1.0 if a == g else (0.25 if a is None else 0.0)

def scores(A, G):
    """A[r][i] = (ax, ay)；G[i] = (gx, gy) → M[r][i] 成对分"""
    return [[sv(ax, gx) * sv(ay, gy) for (ax, ay), (gx, gy) in zip(row, G)] for row in A]

def T_stat(M, rng, R):
    n = len(M[0]); idx = list(range(n)); tot = 0.0
    for _ in range(R):
        rng.shuffle(idx); h = n // 2; a, b = idx[:h], idx[h:]
        for sel, val in ((a, b), (b, a)):
            best = max(range(len(M)), key=lambda r: sum(M[r][i] for i in sel))
            tot += sum(M[best][i] for i in val) / len(val)
    return tot / (2 * R)

def run(S, R=50, B=1000, seed=0):
    names, A = answers(S)
    locs = [replay.parse(s["x"]["story"])[1] for s in S]
    G = [(s["x"]["gold"], s["y"]["gold"]) for s in S]
    rng = random.Random(seed)
    T = T_stat(scores(A, G), rng, R)
    full = scores(A, G); top = max(range(len(names)), key=lambda r: sum(full[r]))
    null = []
    for _ in range(B):
        Gn = [tuple(rng.sample(L, 2)) for L in locs]
        null.append(T_stat(scores(A, Gn), rng, max(1, R // 10)))
    null.sort(); q95 = null[int(.95 * B) - 1]
    return dict(pairs=len(S), T=round(T, 4), null_q95=round(q95, 4), null_mean=round(sum(null) / B, 4),
                in_sample_max=round(sum(full[top]) / len(S), 4), in_sample_best=names[top],
                shortcut=bool(T > q95 and T > .25))

def cross(by_level, B=1000, seed=0):
    """跨阶先挑后验（coordinating agent 选 A 后加；看到 core3 3/4 阶小样本后定）：对每个有序阶对 (i, j)，在 i 阶全部对上挑均值最高的锚点规则，
    到 j 阶全部对上算期望成对分 = T_ij；零假设 = 两阶金标都换成随机两处、同法 B 次取 95% 分位。
    任一 T_ij > Q95_ij 且 > .25 → 不过。比单阶对半切多一倍挑选/验证对数，检验力更高。"""
    rng = random.Random(seed)
    pre = {}
    for n, S in by_level.items():
        names, A = answers(S)
        pre[n] = (names, A, [replay.parse(s["x"]["story"])[1] for s in S], [(s["x"]["gold"], s["y"]["gold"]) for s in S])
    out = []
    for i in pre:
        for j in pre:
            if i == j: continue
            names, Ai, Li, Gi = pre[i]; _, Aj, Lj, Gj = pre[j]
            def T(Gi_, Gj_):
                Mi, Mj = scores(Ai, Gi_), scores(Aj, Gj_)
                b = max(range(len(Mi)), key=lambda r: sum(Mi[r]))
                return b, sum(Mj[b]) / len(Gj_)
            b, t = T(Gi, Gj)
            null = sorted(T([tuple(rng.sample(l, 2)) for l in Li], [tuple(rng.sample(l, 2)) for l in Lj])[1] for _ in range(B))
            q = null[int(.95 * B) - 1]
            out.append(dict(select=i, validate=j, rule=names[b], T=round(t, 4), null_q95=round(q, 4), shortcut=bool(t > q and t > .25)))
    return out


def validate(Ssel, Sval):
    names, A1 = answers(Ssel); _, A2 = answers(Sval)
    M1 = scores(A1, [(s["x"]["gold"], s["y"]["gold"]) for s in Ssel]); M2 = scores(A2, [(s["x"]["gold"], s["y"]["gold"]) for s in Sval])
    best = max(range(len(names)), key=lambda r: sum(M1[r]))
    return dict(best=names[best], select=round(sum(M1[best]) / len(Ssel), 4), holdout=round(sum(M2[best]) / len(Sval), 4))

if __name__ == "__main__":
    if sys.argv[1] == "--select":
        print(validate(json.load(open(sys.argv[2])), json.load(open(sys.argv[4])))); sys.exit()
    S = json.load(open(sys.argv[1]))
    R = int(sys.argv[2]) if len(sys.argv) > 2 else 50
    B = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
    out = {}
    for n in sorted({s["n"] for s in S}):
        out[n] = run([s for s in S if s["n"] == n], R, B)
        print(n, out[n])
    if len(sys.argv) > 4: json.dump(out, open(sys.argv[4], "w"), ensure_ascii=False, indent=1)
