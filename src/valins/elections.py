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
    split_ms: int | None = None


@dataclass(frozen=True)
class Result:
    # Each pair is (deadline in ms, local confirmations among active nodes).
    deadlines: tuple
    active: int
    first_support: tuple
    first_majority: bool
    # Per active node, actual confirmation time for each sequential height.
    confirmed_at: tuple
    direct: int
    forwarded: int
    repairs: int

    def completed(self, blocks):
        return bool(self.active) and all(
            len(row) >= blocks for row in self.confirmed_at
        )

    def on_time(self, blocks):
        return (
            0 < blocks <= len(self.deadlines)
            and self.active > 0
            and all(count == self.active for _, count in self.deadlines[:blocks])
        )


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


class Network:
    """A message is identified by its original voter and turn, even after relay."""

    def __init__(self, case, seed, interval, delay, relay, first_final=None):
        self.case = case
        self.cut_until = (
            case.split_turns * interval if case.split_ms is None else case.split_ms
        )
        self.delay = delay
        self.relay = relay
        self.first_final = first_final
        self.active = tuple(
            i for i in range(len(case.weights)) if i not in case.offline
        )
        self.inbox = {i: {} for i in self.active}
        self.queue = []
        # Additional copies never consume draws from the direct delivery stream.
        self.streams = [Random(seed), Random(f"relay-{seed}"), Random(f"repair-{seed}")]
        self.counts = [0, 0, 0]

    def link(self, at, sender, dst, channel):
        self.counts[channel] += 1
        rng = self.streams[channel]
        latency = rng.randint(0, self.delay)
        lost = rng.randrange(100) < self.case.loss
        cut = at < self.cut_until and (sender < 2) != (dst < 2)
        return None if cut or lost else at + latency

    def publish(self, at, origin, tip):
        self.inbox[origin][len(tip), origin] = tip
        for dst in self.active:
            if dst != origin:
                arrival = self.link(at, origin, dst, 0)
                if arrival is not None:
                    heappush(self.queue, (arrival, origin, dst, tip, True))

    def request(self, at, dst, turn):
        # Request missing ballots from peers. Snapshot their knowledge at request
        # time, never the simulator's global list of emitted votes.
        for peer in self.active:
            if peer == dst:
                continue
            arrived = self.link(at, dst, peer, 2)
            if arrived is None:
                continue
            for (t, origin), tip in self.inbox[peer].items():
                if t == turn and (t, origin) not in self.inbox[dst]:
                    reply = self.link(arrived, peer, dst, 2)
                    if reply is not None:
                        heappush(self.queue, (reply, origin, dst, tip, False))

    def deliver(self, until):
        while self.queue and self.queue[0][0] <= until:
            at, origin, dst, tip, direct = heappop(self.queue)
            key = (len(tip), origin)
            if key in self.inbox[dst]:
                continue
            self.inbox[dst][key] = tip
            if direct and (
                self.relay
                or (self.first_final is not None and len(tip) >= self.first_final)
            ):
                for peer in self.active:
                    if peer not in (origin, dst):
                        arrival = self.link(at, dst, peer, 1)
                        if arrival is not None:
                            heappush(self.queue, (arrival, origin, peer, tip, False))

    def latest(self, node, step):
        # A peer ahead of this node can already have sent a future vote.
        tips = {}
        for (turn, voter), tip in self.inbox[node].items():
            if turn <= step and turn > len(tips.get(voter, ())):
                tips[voter] = tip
        return tips

    def winner(self, node, checkpoint, turn, quorum):
        height = len(checkpoint) + 1
        votes = Counter()
        for (t, voter), tip in self.inbox[node].items():
            if t == turn and tip[: height - 1] == checkpoint:
                votes[tip[:height]] += self.case.weights[voter]
        return next((path for path, weight in votes.items() if weight >= quorum), None)


def run(
    case,
    seed,
    turns=6,
    interval=10000,
    delay=500,
    blocks=3,
    *,
    trace=None,
    relay=False,
    relay_final=False,
    extra=0,
):
    if turns < 2 or interval <= 0 or delay < 0 or blocks < 1 or extra < 0:
        raise ValueError("invalid simulation parameters")
    weights = case.weights
    quorum = sum(weights) // 2 + 1
    net = Network(case, seed, interval, delay, relay, turns if relay_final else None)
    active = net.active
    checkpoints = {i: () for i in active}
    confirmed = {i: [] for i in active}
    cursor = {i: 0 for i in active}
    deadlines = []
    first_support = []
    first_majority = False
    last = turns + blocks - 1

    for step in range(last + extra):
        start = step * interval
        sent = {}
        for i in active:
            checkpoint = checkpoints[i]
            if cursor[i] >= turns + len(checkpoint):
                if extra:
                    net.request(start, i, cursor[i])
                continue
            if cursor[i] == last:
                continue
            prefix = preferred(checkpoint, net.latest(i, cursor[i]), weights)
            candidate = 0 if i < 2 else (1 if i < 4 else 2)
            cursor[i] += 1
            sent[i] = prefix + (candidate,) * (cursor[i] - len(prefix))
            net.publish(start, i, sent[i])
        checkpoint = min(checkpoints.values(), key=len, default=())
        if (
            trace is not None
            and step < last
            and len(sent) == len(active)
            and active
            and min(cursor.values()) == step + 1
        ):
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
        end = (step + 1) * interval
        net.deliver(end)
        if step + 1 < turns:
            continue
        # Catch up in order from the original voters' messages. Once a later
        # height already has a quorum, skip its ballot rather than voting late.
        for i in active:
            while len(checkpoints[i]) < blocks:
                turn = turns + len(checkpoints[i])
                if turn > step + 1:
                    break
                winner = net.winner(i, checkpoints[i], turn, quorum)
                if winner is None:
                    break
                checkpoints[i] = winner
                cursor[i] = turn
                confirmed[i].append(end)
        height = step + 2 - turns
        if height <= blocks:
            count = sum(len(path) >= height for path in checkpoints.values())
            deadlines.append((end, count))
            if height == 1:
                first_majority = first_support[-1] >= quorum
            if not extra and count != len(active):
                break
        if all(len(path) == blocks for path in checkpoints.values()):
            break
    longest = max(checkpoints.values(), key=len, default=())
    assert all(path == longest[: len(path)] for path in checkpoints.values())
    return Result(
        tuple(deadlines),
        len(active),
        tuple(first_support),
        first_majority,
        tuple(tuple(confirmed[i]) for i in active),
        *net.counts,
    )


def report(args):
    print(
        f"{args.turns} turnos de {args.interval_ms} ms | ensaios: {args.runs} | semente {args.seed} | atraso máximo {args.max_delay_ms} ms"
    )
    print(
        "Cenário | 1º bloco sem maioria emitida | 1º bloco com algum nó ativo atrasado | 3 blocos no prazo | 3 blocos até o fim | envios médios"
    )
    mode = "todos" if args.relay else "definitivos" if args.relay_final else "desligado"
    print(f"Repasse {mode} | turnos extras {args.recovery_turns}")
    for case in (
        Case("normal"),
        Case("perda de 20%", loss=20),
        Case("divisão inicial 55/45", split_turns=args.turns // 2),
        Case("reconexão 55/45 após a 1ª apuração", split_turns=args.turns),
        Case(
            "reconexão 50/50 após a 1ª apuração",
            weights=(25, 25, 20, 15, 15),
            split_turns=args.turns,
        ),
        Case(
            "divisão contínua 55/45", split_turns=args.turns + 2 + args.recovery_turns
        ),
        Case(
            "divisão contínua 50/50",
            weights=(25, 25, 20, 15, 15),
            split_turns=args.turns + 2 + args.recovery_turns,
        ),
        Case("50% offline", weights=(70, 25, 20, 15, 10), offline=(0,)),
    ):
        results = [
            run(
                case,
                args.seed + i,
                args.turns,
                args.interval_ms,
                args.max_delay_ms,
                relay=args.relay,
                relay_final=args.relay_final,
                extra=args.recovery_turns,
            )
            for i in range(args.runs)
        ]
        print(
            case.name,
            sum(not x.first_majority for x in results),
            sum(x.deadlines[0][1] != x.active for x in results),
            sum(x.on_time(3) for x in results),
            sum(x.completed(3) for x in results),
            round(
                sum(x.direct + x.forwarded + x.repairs for x in results) / len(results),
                1,
            ),
            sep=" | ",
        )


def compare(runs, seed, delay):
    """Compare fixed ballots, keeping the cut and post-deadline budget in ms."""
    print(
        f"{runs} ensaios por linha | semente {seed} | atraso máximo {delay} ms | perda 20% | repasse"
    )
    print(
        "Turnos | corte 50/50 | 1º sem maioria | 3 no prazo | 4 no prazo | 4 até 60 s após o prazo"
    )
    for turns in (3, 4, 6):
        for seconds in (10, 15):
            for cut in (0, 20, 30):
                case = (
                    Case("perda", loss=20)
                    if not cut
                    else Case(
                        "divisão",
                        weights=(25, 25, 20, 15, 15),
                        loss=20,
                        split_ms=cut * 1000,
                    )
                )
                results = [
                    run(
                        case,
                        seed + i,
                        turns,
                        seconds * 1000,
                        delay,
                        4,
                        relay=True,
                        extra=60 // seconds,
                    )
                    for i in range(runs)
                ]
                print(
                    f"{turns} × {seconds} s",
                    f"{cut} s" if cut else "sem corte",
                    sum(not r.first_majority for r in results),
                    sum(r.on_time(3) for r in results),
                    sum(r.on_time(4) for r in results),
                    sum(r.completed(4) for r in results),
                    sep=" | ",
                    flush=True,
                )
