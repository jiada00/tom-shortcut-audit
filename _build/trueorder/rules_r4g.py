"""第四轮外审（GPT，review/r3_gpt.md）给出的规则，原样收录。"""
import replay


def turnaround(story, chain, opts):
    last = chain[-1]
    middle = chain[1:-1]
    actions = {"enter", "leave", "peek", "unpeek"}
    events = [
        e for e in replay.parse(story)[2]
        if e["t"] == "move" or e.get("tid") in actions
    ]

    def prefix_enters(i):
        return (
            0 <= i < len(events)
            and events[i].get("tid") == "enter"
            and events[i]["actor"] in chain[:-1]
        )

    for j in range(1, len(events) - 1):
        here, after = events[j], events[j + 1]
        if not (
            here["actor"] == last and here.get("tid") == "enter"
            and after["actor"] == last and after.get("tid") == "leave"
        ):
            continue

        # 从末人回屋又出屋的位置，倒推他此前在走廊的这一段。
        boundary = max(
            (k for k in range(j)
             if events[k]["actor"] == last
             and events[k].get("tid") in ("enter", "leave")),
            default=-1,
        )
        for i in range(boundary + 1, j):
            peek = events[i]
            if peek["actor"] != last or peek.get("tid") != "peek":
                continue
            if not (prefix_enters(i - 1) or prefix_enters(i + 1)):
                continue

            if not prefix_enters(i - 1):
                # 先贴玻璃。取贴上之后、末人回屋之前的最后一次挪动。
                return next(
                    (e["dest"] for e in reversed(events[i + 1:j])
                     if e["t"] == "move"),
                    None,
                )

            # 先进屋。从近到远找中间人离开玻璃的动作，
            # 取其后到下一次中间人进出门之前的最后一次挪动。
            for u in range(i - 1, -1, -1):
                if events[u].get("tid") != "unpeek" or events[u]["actor"] not in middle:
                    continue
                dest = None
                for e in events[u + 1:i]:
                    if e["actor"] in middle and e.get("tid") in ("enter", "leave"):
                        break
                    if e["t"] == "move":
                        dest = e["dest"]
                if dest is not None:
                    return dest
            return None
    return None


turnaround.order_free = True
RULES = {"turnaround": turnaround}
