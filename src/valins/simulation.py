"""Paired, single-height delivery experiments with real local cryptography."""

from contextlib import closing, ExitStack
from dataclasses import dataclass
from random import Random
from heapq import heappush, heappop
from itertools import product
from time import perf_counter
from .block import Window, LIMIT
from .consensus import Round, Journal, Timing, VOTE
from .crypto import keygen, sign
from .ledger import Account, Identity, Checkpoint, Transfer, Signed


@dataclass(frozen=True)
class Scenario:
    name: str
    leader_weight: int = 30
    offline: bool = False
    split: bool = False
    loss: int = 0


@dataclass(frozen=True)
class Result:
    active: int
    confirmed: int
    distinct_votes: int
    last_ms: int | None
    conflicts: bool
    direct: int
    forwarded: int
    duplicates: int


class Fixture:
    def __init__(self, leader_weight):
        self.keys = [keygen() for _ in range(5)]
        owner, secret = keygen()
        weights = [leader_weight, 25, 20, 15, 10]
        accounts = tuple(
            Account(str(i), Identity(f"u{i}@local", owner, key), weight)
            for i, ((key, _), weight) in enumerate(zip(self.keys, weights))
        )
        self.root = Window(Checkpoint("sim", accounts))
        t = Transfer("sim", "0", "1", 1, 1, 0)
        paid = self.root.append(Signed(t, sign(secret, t.canonical())))
        self.paths = {}
        for w in (paid, self.root.append()):
            for _ in range(LIMIT - 1):
                w = w.append()
            self.paths[w.blocks[0].digest()] = w


def run(fixture, scenario, timing, seed, max_delay, *, relay=False):
    # Draw once per directed link and phase, independent of message ordering.
    rng = Random(seed)
    ids = range(int(scenario.offline), len(fixture.keys))
    chosen = sorted(fixture.paths)
    Random(seed).shuffle(chosen)

    def side(i):
        return int(i >= 2)

    def link(i, k):
        delay = rng.randint(0, max_delay)
        lost = rng.randrange(100) < scenario.loss
        return None if lost or (scenario.split and side(i) != side(k)) else delay

    links = {
        (phase, i, k): link(i, k)
        for phase in range(2)
        for i in ids
        for k in ids
        if i != k
    }
    nodes = {}
    opinions = {}
    with ExitStack() as stack:
        journals = {}
        for i in ids:
            r = Round(fixture.root, timing, draw=rng.randrange)
            for w in fixture.paths.values():
                r.register(w.blocks[0])
            nodes[i] = r
            journals[i] = stack.enter_context(closing(Journal(":memory:")))
            key, sk = fixture.keys[i]
            at = r.opinion_at(key)
            opinions[i] = (at, r.opinion(journals[i], key, sk, chosen[side(i)], at))
        # Independent stream after drawing the original links and opinion times.
        extra = {
            (phase, origin, i, k): link(i, k)
            for phase, origin, i, k in product(range(2), ids, ids, ids)
            if relay and len({origin, i, k}) == 3
        }
        direct = forwarded = duplicates = 0
        confirmations = {}

        def deliver(phase, messages, deadline=None):
            nonlocal direct, forwarded, duplicates
            queue = []
            seen = {k: set() for k in ids}

            def send(at, origin, sender, previous):
                nonlocal direct, forwarded
                for dst in ids:
                    if dst in (origin, sender, previous):
                        continue
                    if sender == origin:
                        direct += 1
                        delay = links[phase, sender, dst]
                    else:
                        forwarded += 1
                        delay = extra[phase, origin, sender, dst]
                    if delay is not None:
                        heappush(queue, (at + delay, origin, sender, dst))

            for origin, (at, msg) in messages.items():
                send(at, origin, origin, origin)
                heappush(queue, (at, origin, origin, origin))
            while queue:
                now, origin, sender, k = heappop(queue)
                if deadline is not None and now > deadline:
                    break
                msg = messages[origin][1]
                if msg in seen[k]:
                    duplicates += 1
                    continue
                r = nodes[k]
                if k != origin:
                    r.receive(msg)
                    if relay:
                        send(now, origin, k, sender)
                seen[k].add(msg)
                if (
                    phase == 1
                    and k not in confirmations
                    and 3 * r.weight(VOTE, msg.block)
                    > 2 * fixture.root.checkpoint.supply
                ):
                    end = r.advance(fixture.paths[msg.block], now)
                    confirmations[k] = (now, end.anchor)

        deliver(0, opinions, timing.maturity)
        votes = {
            k: (timing.maturity, r.vote(journals[k], *fixture.keys[k], timing.maturity))
            for k, r in nodes.items()
        }
        deliver(1, votes)
        return Result(
            len(ids),
            len(confirmations),
            len({v.block for _, v in votes.values()}),
            max((t for t, _ in confirmations.values()), default=None),
            len({h for _, h in confirmations.values()}) > 1,
            direct,
            forwarded,
            duplicates,
        )


def report(args):
    start = perf_counter()
    normal = Fixture(30)
    concentrated = Fixture(70)
    print(
        f"Simulação local | {args.runs} rodada(s) por linha | semente {args.seed} | ciclo {args.cycle_ms} ms"
    )
    print(
        "Cenário | modo | atraso máximo (ms) | preferência | confirmações/nós ativos | rodadas divididas | conflitos | última confirmação virtual (ms) | diretas | retransmissões | cópias ignoradas"
    )
    for case in [
        Scenario("base"),
        Scenario("atraso extremo"),
        Scenario("perda 20%", loss=20),
        Scenario("partição", split=True),
        Scenario("líder ausente", offline=True),
        Scenario("líder 50% ausente", 70, True),
    ]:
        fixture = normal if case.leader_weight == 30 else concentrated
        delay = (
            args.cycle_ms * LIMIT
            if case.name == "atraso extremo"
            else args.max_delay_ms
        )
        for wait, relay in product((3000, 6000), (False, True)):
            results = [
                run(
                    fixture,
                    case,
                    Timing(args.cycle_ms, wait),
                    args.seed + i,
                    delay,
                    relay=relay,
                )
                for i in range(args.runs)
            ]
            last = max(
                (r.last_ms for r in results if r.last_ms is not None), default="—"
            )
            print(
                f"{case.name} | {'repasse' if relay else 'direto'} | {delay} | {wait//1000}s | {sum(r.confirmed for r in results)}/{sum(r.active for r in results)} | {sum(r.distinct_votes>1 for r in results)} | {sum(r.conflicts for r in results)} | {last} | {sum(r.direct for r in results)} | {sum(r.forwarded for r in results)} | {sum(r.duplicates for r in results)}"
            )
    print(
        f"Tempo real de execução local {perf_counter()-start:.2f} s. Atrasos sintéticos, sem tráfego de internet."
    )
