import replay


def candidates(story, chain):
    _, locs, events = replay.parse(story)
    last = chain[-1]
    outside = set()
    peeking = False
    witnessed = False
    first_unpeek = False
    early = None
    choice = None

    for event in events:
        actor = event["actor"]
        if event["t"] == "move":
            if first_unpeek and early is None:
                early = event["dest"]
            if peeking and outside == {last}:
                choice = event["dest"] if witnessed else None
            continue

        action = event["tid"]
        if action == "leave":
            outside.add(actor)
        elif action == "enter":
            outside.discard(actor)

        # 只记录这一类公开位置组合下是否出现过离开玻璃的动作。
        if (
            actor in chain[1:-1]
            and action == "unpeek"
            and chain[0] not in outside
            and last not in outside
        ):
            first_unpeek = True

        if actor == last:
            if action == "peek":
                peeking = True
                witnessed = all(p in outside for p in chain[:-1])
            elif action in ("enter", "leave", "unpeek"):
                peeking = False

    return choice, early, locs


def header(story, chain, opts):
    choice, _, locs = candidates(story, chain)
    return choice or locs[0]


def anchor(story, chain, opts):
    choice, early, _ = candidates(story, chain)
    return choice or early or opts[0]


RULES = {"header": header, "anchor": anchor}
