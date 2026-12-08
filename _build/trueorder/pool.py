"""候选池：并行出 n 阶候选对（核心构造 + 随机扰动 + 低温爬山），只收账本侧全满的；文本侧判定与回放核对在 build_set.py。
用法：python pool.py n count out.jsonl [workers]"""
import sys, json, random, math, time
from multiprocessing import Pool
import search as S, gen


def climb(n, seed, steps=4000):
    rng = random.Random(seed)
    got = S.init_core(rng, n)
    if not got:
        return dict(fail="init", seed=seed)
    ev, ctx, people = got
    for _ in range(rng.randint(1, 4)):  # 扰动：盲插/盲删，保持合法即可
        c = S.mutate(rng, ev, people, ctx["chain"], ctx)
        if c is not None:
            ev = c
    best, ok, why = S.score(ev, ctx, people)
    cap = max(12 * n + 14, len(ev) + 10)  # core2 起点比旧上限长（评审 ① 第二轮后）
    for step in range(steps):
        if ok:
            break
        c = S.mutate(rng, ev, people, ctx["chain"], ctx)
        if c is None or len(c) > cap or len(c) < 3 * n + 3:
            continue
        sc, o2, w2 = S.score(c, ctx, people)
        if sc >= best or rng.random() < math.exp((sc - best) / 0.3):
            ev, best, ok, why = c, sc, o2, w2
    if not ok:
        return dict(fail="climb", seed=seed, why=why)  # 爬山结束时仍未满足的判定项（规则名或 eff/same/prefix/robust）
    a, b = S.versions(ev)
    for e in a + b:
        e.pop("sw", None)
    return dict(n=n, seed=seed, ctx=ctx, people=people, ev=[a, b])


def job(args):
    return climb(*args)


if __name__ == "__main__":
    n, count, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    w = int(sys.argv[4]) if len(sys.argv) > 4 else 8
    off = int(sys.argv[5]) if len(sys.argv) > 5 else 0  # 种子起点偏移：并行加开一组时与已在跑的一组错开（不重叠）
    t, got, tried = time.time(), 0, 0
    seed = 9_000_000 * n + 600_000  # core3b 种子段（core3a 用 +300_000，已移 pool/old_core3a/）
    def seeds():
        for i in range(off, off + 2500):  # 有限（Pool 会预取整个迭代器）
            yield (n, seed + i)
    with open(out, "w") as f, open(out.replace(".jsonl", ".stats.jsonl"), "w") as fs, Pool(w) as pool:
        for r in pool.imap_unordered(job, seeds()):
            tried += 1
            if r and "fail" in r:
                fs.write(json.dumps(r, ensure_ascii=False) + "\n"); fs.flush(); continue
            fs.write(json.dumps(dict(ok=True, seed=r["seed"])) + "\n"); fs.flush()
            if r:
                f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush(); got += 1
            if got >= count:
                pool.terminate(); break
    print(n, f"got {got} tried {tried} rate {got/tried:.2f} {time.time()-t:.0f}s")
