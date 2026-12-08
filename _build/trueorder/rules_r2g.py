"""评审 ① 第二轮 GPT（codex，review-xfamily.sh gpt）给出的规则，原样收录（review/r1b_gpt.md）。"""

import replay


def public_peek(story, chain, opts):
    _, _, events = replay.parse(story)
    outer = set(chain[:-1])
    inner = chain[-1]
    outside = set()
    shared_peek = False
    answer = None

    for event in events:
        if event["t"] == "move":
            if outer.isdisjoint(outside) and (inner not in outside or shared_peek):
                answer = event["dest"]
            continue

        who = event["actor"]
        action = event["tid"]
        if action == "leave":
            outside.add(who)
        elif action == "enter":
            outside.discard(who)

        if who == inner:
            if action == "peek":
                shared_peek = outer.issubset(outside)
            elif action in ("unpeek", "enter", "leave"):
                shared_peek = False

    return answer


def public_peek_choice(story, chain, opts):
    answer = public_peek(story, chain, opts)
    return answer if answer in opts else opts[0]


RULES = {
    "public_peek": public_peek,
    "public_peek_choice": public_peek_choice,
}
