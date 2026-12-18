"""Virtual-time tip elections. No cryptography, money or live consensus changes."""

from collections import Counter
from dataclasses import dataclass
from heapq import heappop, heappush
from random import Random


@dataclass(frozen=True)
class Case:
    name: str
    weights: tuple = (30, 25, 20, 15, 10)
    loss: int = 0
    split_turns: int = 0
    offline: tuple = ()


@dataclass(frozen=True)
class Result:
    # Each pair is (deadline in ms, local confirmations among active nodes).
    deadlines: tuple
    active: int
    first_support: tuple
    first_majority: bool


def preferred(checkpoint, tips, weights):
    """Follow the heaviest child at each fork, using just one tip per voter."""
    path = checkpoint
    while True:
        counts = Counter()
        for voter, tip in tips.items():
            if len(tip) > len(path) and tip[: len(path)] == path:
                counts[tip[len(path)]] += weights[voter]
        if not counts:
            return path
        path += (min(counts, key=lambda child: (-counts[child], child)),)


def run(case, seed, turns=6, interval=10000, delay=500, blocks=3, *, trace=None):
    if turns < 2 or interval <= 0 or delay < 0 or blocks < 1:
        raise ValueError("invalid simulation parameters")
    rng = Random(seed)
    weights = case.weights
    quorum = sum(weights) // 2 + 1
    active = [i for i in range(len(weights)) if i not in case.offline]
    views = {i: {} for i in active}
    queue = []
    checkpoint = ()
    deadlines = []
    first_support = []
    first_majority = False

    for step in range(turns + blocks - 1):
        # One message per voter. The largest representative's candidate is
        # initially preferred by the first two nodes, with two rival proposals.
        sent = {}
        for i in active:
            prefix = preferred(checkpoint, views[i], weights)
            # Late votes can point to an older, heavier branch. Rebuild its
            # missing descendants locally before proposing the next block.
            candidate = 0 if i < 2 else (1 if i < 4 else 2)
            sent[i] = prefix + (candidate,) * (step + 1 - len(prefix))
        if trace is not None:
            # Global support of the leading branch at each open height.
            branch = preferred(checkpoint, sent, weights)
            trace.append(
                dict(
                    time=step * interval,
                    checkpoint=len(checkpoint),
                    blocks=[
                        dict(
                            height=h,
                            turn=step + 2 - h,
                            support=sum(
                                weights[i]
                                for i, tip in sent.items()
                                if tip[:h] == branch[:h]
                            ),
                        )
                        for h in range(len(checkpoint) + 1, step + 2)
                    ],
                )
            )
        if step < turns:
            counts = Counter()
            for voter, tip in sent.items():
                counts[tip[0]] += weights[voter]
            first_support.append(max(counts.values(), default=0))
        for sender in active:
            for dst in active:
                if sender == dst:
                    views[dst][sender] = sent[sender]
                    continue
                latency = rng.randint(0, delay)
                lost = rng.randrange(100) < case.loss
                split = step < case.split_turns and (sender < 2) != (dst < 2)
                if not lost and not split:
                    heappush(
                        queue, (step * interval + latency, sender, dst, sent[sender])
                    )
        end = (step + 1) * interval
        while queue and queue[0][0] <= end:
            _, sender, dst, tip = heappop(queue)
            if len(tip) > len(views[dst].get(sender, ())):
                views[dst][sender] = tip
        if step + 1 < turns:
            continue
        # Only this turn's signatures would be definitive for the oldest block.
        height = len(checkpoint) + 1
        winners = []
        for view in views.values():
            votes = Counter()
            for voter, tip in view.items():
                if len(tip) == step + 1:
                    votes[tip[:height]] += weights[voter]
            winners.extend(path for path, weight in votes.items() if weight >= quorum)
        deadlines.append((end, len(winners)))
        if height == 1:
            first_majority = first_support[-1] >= quorum
        # Do not assume a lagging node has caught up. Stop the experiment here.
        if not winners or len(winners) != len(active):
            break
        assert len(set(winners)) == 1
        checkpoint = winners[0]
    return Result(tuple(deadlines), len(active), tuple(first_support), first_majority)


def report(args):
    print(
        f"{args.turns} turnos de {args.interval_ms} ms | ensaios: {args.runs} | semente {args.seed} | atraso máximo {args.max_delay_ms} ms"
    )
    print(
        "Cenário | 1º bloco sem maioria emitida | 1º bloco com algum nó ativo atrasado | 3 blocos confirmados por todos no prazo"
    )
    for case in (
        Case("normal"),
        Case("perda de 20%", loss=20),
        Case("divisão inicial 55/45", split_turns=args.turns // 2),
        Case("divisão contínua 55/45", split_turns=args.turns + 2),
        Case(
            "divisão contínua 50/50",
            weights=(25, 25, 20, 15, 15),
            split_turns=args.turns + 2,
        ),
        Case("50% offline", weights=(70, 25, 20, 15, 10), offline=(0,)),
    ):
        results = [
            run(case, args.seed + i, args.turns, args.interval_ms, args.max_delay_ms)
            for i in range(args.runs)
        ]
        print(
            case.name,
            sum(not x.first_majority for x in results),
            sum(x.deadlines[0][1] != x.active for x in results),
            sum(
                len(x.deadlines) == 3 and x.deadlines[-1][1] == x.active
                for x in results
            ),
            sep=" | ",
        )
