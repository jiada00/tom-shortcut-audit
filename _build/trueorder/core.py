"""构造核心（见 readme 三）：给定 n、交换所在层 k，造出基础事件序列（含 sw 标记）。"""
import random
import gen

def core(rng, n, k, z, A, locs):
    a, b, c, d = locs  # a=y 金标 b=x 金标 c/d=其余
    E = []
    mv = lambda dest: E.append(dict(kind="move", actor=z, dest=dest))
    act = lambda p, t, sw=False: E.append(dict(kind="act", actor=p, tid=t, **({"sw": True} if sw else {})))
    E.append(dict(kind="place", actor=z, dest=c))
    w = rng.choice(A[1:]); act(w, "leave"); act(w, "enter")      # 热身：首个离场前的位置 = c
    for _ in range(rng.choice([1, 1, 2])):   # 诱饵段：全员出屋、有人贴玻璃又走开、全员回屋（无挪动，不改各层金标）
        out = rng.sample(A, n)
        for p in out: act(p, "leave")
        pk = A[n-1] if rng.random() < 0.7 else rng.choice(A[:n-1])
        act(pk, "peek"); act(pk, "unpeek")
        for p in rng.sample(A, n): act(p, "enter")
        if rng.random() < 0.5:
            mv(rng.choice([a, d]))
    mv(a)
    act(A[n-1], "leave")
    for p in rng.sample(A[:n-1], n-1): act(p, "leave")
    if rng.random() < 0.5:   # 基础序列里两种顺序随机，x/y 名随后再随机
        act(A[n-1], "peek", True); act(A[k-1], "enter", True)
    else:
        act(A[k-1], "enter", True); act(A[n-1], "peek", True)
    for p in rng.sample([A[i] for i in range(n-1) if i != k-1], n-2): act(p, "enter")
    mv(b)
    for p in rng.sample(A[:n-1], n-1): act(p, "leave")
    act(A[n-1], "unpeek")
    act(A[n-2], "enter")
    act(A[n-1], "peek")
    for p in rng.sample(A[:n-2], n-2): act(p, "enter")
    mv(c)
    cur = c
    for i in range(n-1, 1, -1):          # 剥层：A_i 离场 → 挪一次（只有前 i-1 层收到）
        act(A[i-1], "leave"); cur = d if cur == c else c; mv(cur)
    return E


def core2(rng, n, k, z, A, locs):
    """评审 ① 第二轮后的构造核心（readme 五）：每一层的「暗中贴玻璃」追踪都必要。
    前段：c2..c(n-1) 在 c_n 不在场时（全链见证口径失效）贴玻璃，按 j 降序（贴着玻璃的人不当见证，peeker_blind 稳健），
          c1 回屋后它们再离开玻璃（c1 没看见 ⇒ 第 j 层仍以为 c_j 在看）→ 挪动 m0（各层都收到，且只靠这些错觉收到）。
    主段：全员出屋，c_n 贴玻璃 ⇄ c_k 回屋（x/y 只换这两句，只翻第 n 层）→ 其余回屋 → 挪动 m。
    剥层：c_n 进出一次，再 c(n-1)..c2 依次离屋，每次后挪一次。全程无人贴着玻璃时有人到走廊（快照变体无关）。"""
    a, b, c, d = locs  # a = 一版金标（m0），b = 另一版金标（m）
    E = []
    mv = lambda dest: E.append(dict(kind="move", actor=z, dest=dest))
    act = lambda p, t, sw=False: E.append(dict(kind="act", actor=p, tid=t, **({"sw": True} if sw else {})))
    E.append(dict(kind="place", actor=z, dest=b))  # m0 之前最后一次「人人都看见」的去处 = b：少追踪一层的捷径会落到错的那个选项上
    if rng.random() < 0.5:
        w = rng.choice(A); act(w, "leave"); act(w, "enter")
    for _ in range(rng.choice([1, 2])):  # 诱饵段：照主段的样子（全员出屋、有人贴玻璃紧挨着有人回屋），但无人留在玻璃前，各层金标不变
        for p in rng.sample(A, n): act(p, "leave")
        pk = A[n-1] if rng.random() < 0.7 else rng.choice(A[1:n-1])
        en = rng.choice([p for p in A if p != pk])
        if rng.random() < 0.5: act(pk, "peek"); act(en, "enter")
        else: act(en, "enter"); act(pk, "peek")
        act(pk, "unpeek")
        for p in rng.sample([p for p in A if p != en], n-1): act(p, "enter")
        if rng.random() < 0.6: mv(rng.choice([c, d])); mv(b)
    for p in rng.sample(A[:n-1], n-1): act(p, "leave")
    for j in range(n-1, 1, -1): act(A[j-1], "peek")
    act(A[0], "enter")
    for j in rng.sample(range(2, n), n-2): act(A[j-1], "unpeek")
    mv(a)
    # 逐层封口：每个 c_j 进出一次（第 j 层得知它没在看）→ 挪到 b（只被 c_j 挡住：去掉 c_j 的捷径会落到 b）→ c_j 回屋；
    # 两次之间 c1 出屋、暗中挪回（去掉任何 j≥2 都仍被 c1 挡住）
    for t_, j in enumerate(rng.sample(range(2, n), n-2)):
        if t_ > 0:
            act(A[0], "leave"); mv(rng.choice([c, d])); act(A[0], "enter")
        act(A[j-1], "enter"); act(A[j-1], "leave"); mv(b); act(A[j-1], "enter")
    act(A[0], "leave"); mv(rng.choice([c, d])); mv(b)   # c_n 看得见、c1 看不见：只看 c_n 的捷径会落到 b
    for p in rng.sample(A[1:], n-1): act(p, "leave")
    mv(rng.choice([c, d]))      # 全链都在走廊，谁也没看见
    if rng.random() < 0.5:
        act(A[n-1], "peek", True); act(A[k-1], "enter", True)
    else:
        act(A[k-1], "enter", True); act(A[n-1], "peek", True)
    for p in rng.sample([A[i] for i in range(n-1) if i != k-1], n-2): act(p, "enter")
    mv(b)
    act(A[n-1], "enter"); act(A[n-1], "leave")
    cur = c; mv(cur)
    for i in range(n-1, 1, -1):
        act(A[i-1], "leave"); cur = d if cur == c else c; mv(cur)
    # 尾部诱饵位（评审 ① 第二轮 DeepSeek P0-2）：全链在走廊时，c_n 贴玻璃/离开玻璃紧挨某人进出屋，先后随机、两版相同；
    # c_n 随即离开玻璃，之后挪到 a 或 b（只有屋里的人看见，到不了第 n 层）。让「找最后一个交换位、查方向表」的结构规则落空。
    act(A[0], "leave")
    for _ in range(rng.choice([1, 2])):
        en = rng.choice(A[:n-1])
        pair = [(A[n-1], "peek"), (en, "enter")]
        rng.shuffle(pair)
        for p_, t_ in pair: act(p_, t_)
        act(A[n-1], "unpeek")
        mv(rng.choice([a, b])); cur = rng.choice([c, d]); mv(cur)
        act(en, "leave")
    mv(d if cur == c else c)
    return E


def core3(rng, n, k, z, A, locs, variant="a"):
    """第三轮外审后的构造核心（readme 五）：在 core2 的语义骨架上去模板化。
    - 四个存放处的角色（两版金标 a/b、其余 c/d）在首句列举顺序之外独立随机；开头摆放处随机，不再是金标。
    - 「m0 之前最后一次人人都看见」= b 改由前段一次公开挪动给出，位置随前段诱饵长短浮动。
    - 前段诱饵（1–3 段，各段结束时全员回屋、再有一次公开挪动，故不改各层金标）三种形状随机：
      P 形：全员出屋，有人贴玻璃与有人回屋相邻（中间可夹一次挪动），离开玻璃，全员回屋；
      U 形：照 m0 段的样子（部分中间人在 c_n 不在场时贴玻璃、c1 回屋、离开玻璃、挪动）——让「离开玻璃后的首次挪动」锚点落空；
      S 形：某人「进屋、出屋、挪动、进屋」——让「第一个封口段之前的挪动」锚点落空。
    - 主段、封口、剥层同 core2；封口段之间可插重复封口（同一 c_j 再封一次，只到前 j-1 层）。
    - 尾部诱饵位同 core2，但离开玻璃之前可夹一次挪动（谁都传不到第 1 层以上），让「后面紧跟离开玻璃」的过滤失效。"""
    a, b, c, d = rng.sample(list(locs), 4)
    E = []
    mv = lambda dest: E.append(dict(kind="move", actor=z, dest=dest))
    act = lambda p, t, sw=False: E.append(dict(kind="act", actor=p, tid=t, **({"sw": True} if sw else {})))
    E.append(dict(kind="place", actor=z, dest=rng.choice([a, b, c, d])))
    L = [a, b, c, d]
    nseg = rng.choice([1, 2, 2, 3])
    # variant b（看到 core3 3/4 阶小样本后，coordinating agent 选 A、只补一次）：段间公开挪动总数 0–5，随机分到 nseg+1 个段间位，
    # 每次以 .5 落在两版金标 a/b、.5 落在 c/d，让「第 k 次挪动」不再指向金标（原 core3：段后 0/1 次、均匀）。
    if variant == "b":
        slots = [0] * (nseg + 1)
        for _ in range(rng.randint(0, 5)): slots[rng.randrange(nseg + 1)] += 1
        fmv = lambda m: [mv(rng.choice([a, b]) if rng.random() < .5 else rng.choice([c, d])) for _ in range(m)]
        fmv(slots[0])
    for si in range(nseg):
        shape = rng.choice("PUS")
        if shape == "P":
            for p in rng.sample(A, n): act(p, "leave")
            pk = rng.choice(A[1:])
            en = rng.choice([p for p in A if p != pk])
            pair = [(pk, "peek"), (en, "enter")]; rng.shuffle(pair)
            for p_, t_ in pair: act(p_, t_)
            if rng.random() < 0.4: mv(rng.choice(L))
            act(pk, "unpeek")
            for p in rng.sample([p for p in A if p != en], n - 1): act(p, "enter")
        elif shape == "U":
            out = rng.sample(A[:n - 1], n - 1)
            for p in out: act(p, "leave")
            pks = [A[j - 1] for j in range(n - 1, 1, -1) if rng.random() < 0.7]
            for p in pks: act(p, "peek")
            act(A[0], "enter")
            for p in rng.sample(pks, len(pks)): act(p, "unpeek")
            mv(rng.choice(L))
            for p in rng.sample(A[1:n - 1], n - 2): act(p, "enter")
        else:
            x = rng.choice(A)
            act(x, "leave"); act(x, "enter"); act(x, "leave"); mv(rng.choice(L)); act(x, "enter")
        if variant == "b":
            fmv(slots[si + 1])
        elif rng.random() < 0.5:
            mv(rng.choice(L))
    mv(b)   # 全员在屋：m0 之前最后一次人人都看见的去处 = b
    for p in rng.sample(A[:n - 1], n - 1): act(p, "leave")
    for j in range(n - 1, 1, -1): act(A[j - 1], "peek")
    act(A[0], "enter")
    for j in rng.sample(range(2, n), n - 2): act(A[j - 1], "unpeek")
    mv(a)
    sealed = []
    for t_, j in enumerate(rng.sample(range(2, n), n - 2)):
        if t_ > 0:
            act(A[0], "leave"); mv(rng.choice([c, d])); act(A[0], "enter")
        act(A[j - 1], "enter"); act(A[j - 1], "leave"); mv(b); act(A[j - 1], "enter")
        sealed.append(j)
        if rng.random() < 0.3:   # 重复封口：c_j 再进出一次，挪动只到前 j-1 层
            act(A[j - 1], "leave"); act(A[0], "leave"); mv(rng.choice([c, d])); act(A[0], "enter")
            act(A[j - 1], "enter"); act(A[j - 1], "leave"); mv(b); act(A[j - 1], "enter")
    act(A[0], "leave"); mv(rng.choice([c, d])); mv(b)
    for p in rng.sample(A[1:], n - 1): act(p, "leave")
    mv(rng.choice([c, d]))
    if rng.random() < 0.5:
        act(A[n - 1], "peek", True); act(A[k - 1], "enter", True)
    else:
        act(A[k - 1], "enter", True); act(A[n - 1], "peek", True)
    for p in rng.sample([A[i] for i in range(n - 1) if i != k - 1], n - 2): act(p, "enter")
    mv(b)
    act(A[n - 1], "enter"); act(A[n - 1], "leave")
    cur = c; mv(cur)
    for i in range(n - 1, 1, -1):
        act(A[i - 1], "leave"); cur = d if cur == c else c; mv(cur)
    act(A[0], "leave")
    for _ in range(rng.choice([1, 2])):
        en = rng.choice(A[:n - 1])
        pair = [(A[n - 1], "peek"), (en, "enter")]
        rng.shuffle(pair)
        for p_, t_ in pair: act(p_, t_)
        if rng.random() < 0.5: mv(rng.choice(L))
        act(A[n - 1], "unpeek")
        mv(rng.choice([a, b])); cur = rng.choice([c, d]); mv(cur)
        act(en, "leave")
    mv(d if cur == c else c)
    return E
