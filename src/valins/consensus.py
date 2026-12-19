"""Single-height experiment. Time is elapsed milliseconds from a trusted local driver."""

from collections import Counter
from dataclasses import dataclass
from hashlib import sha384
import json
import re
from secrets import randbelow
import sqlite3

from .block import Block, Window, LIMIT, state_hash
from .crypto import verify, sign
from .ledger import token, number

OPINION = "OPINION"
VOTE = "VOTE"


@dataclass(frozen=True)
class Timing:
    cycle: int = 60000
    preference: int = 6000
    jitter: int = 9000

    def __post_init__(self):
        if number(self.preference) + number(self.jitter) >= number(self.cycle, 1):
            raise ValueError("opinion period must fit in one cycle")

    @property
    def maturity(self):
        return self.cycle * LIMIT

    @property
    def tally_at(self):
        return self.maturity + self.cycle


@dataclass(frozen=True)
class Context:
    network: str
    height: int
    parent: str
    state: str


@dataclass(frozen=True)
class Ballot:
    context: Context
    kind: str
    node: bytes
    block: str
    signature: bytes = b""

    def payload(self):
        c = self.context
        if self.kind not in (OPINION, VOTE, "TIP4") or any(
            not re.fullmatch("[0-9a-f]{96}", h) for h in (self.block, c.parent, c.state)
        ):
            raise ValueError("invalid ballot")
        return json.dumps(
            [
                "VALINS",
                "3",
                self.kind,
                token(c.network),
                str(number(c.height, 1)),
                c.parent,
                c.state,
                self.node.hex(),
                self.block,
            ],
            separators=(",", ":"),
        ).encode("ascii")

    def check(self):
        verify(self.node, self.payload(), self.signature)


@dataclass(frozen=True)
class Evidence:
    first: Ballot
    second: Ballot

    def digest(self):
        a, b = self.first, self.second
        a.check()
        b.check()
        if (a.context, a.kind, a.node) != (
            b.context,
            b.kind,
            b.node,
        ) or a.block == b.block:
            raise ValueError("not conflicting statements")
        hashes = sorted(sha384(x.payload()).digest() for x in (a, b))
        return sha384(b"VALINS/1/EVIDENCE/" + b"".join(hashes)).hexdigest()

    def export(self):
        self.digest()
        return json.dumps(
            [
                [b.payload().decode("ascii"), b.signature.hex()]
                for b in (self.first, self.second)
            ],
            separators=(",", ":"),
        )

    @classmethod
    def restore(cls, data):
        def read(entry):
            payload, signature = entry
            _, _, kind, network, height, parent, state, key, block = json.loads(payload)
            context = Context(network, int(height), parent, state)
            msg = Ballot(
                context, kind, bytes.fromhex(key), block, bytes.fromhex(signature)
            )
            if msg.payload().decode("ascii") != payload:
                raise ValueError("noncanonical evidence")
            return msg

        first, second = json.loads(data)
        proof = cls(read(first), read(second))
        proof.digest()
        return proof


class Journal:
    """A signer must use the same durable file for its entire lifetime."""

    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS signed(
            network TEXT, height INTEGER, kind TEXT, node BLOB, payload BLOB, signature BLOB,
            PRIMARY KEY(network,height,kind,node)) WITHOUT ROWID""")

    def close(self):
        self.db.close()

    def _issue(self, request, secret):
        from dataclasses import replace

        key = (
            request.context.network,
            request.context.height,
            request.kind,
            request.node,
        )
        payload = request.payload()
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.db.execute(
                "SELECT payload,signature FROM signed WHERE network=? AND height=? AND kind=? AND node=?",
                key,
            ).fetchone()
            if old:
                if old[0] != payload:
                    raise ValueError("already signed another statement")
                signature = old[1]
            else:
                signature = sign(secret, payload)
                self.db.execute(
                    "INSERT INTO signed VALUES (?,?,?,?,?,?)",
                    (*key, payload, signature),
                )
            result = replace(request, signature=signature)
            result.check()
        return result


class Round:
    def __init__(self, window: Window, timing=Timing(), *, draw=randbelow):
        self._draw = draw
        self.base = window.branch(0)
        cp = window.checkpoint
        self.context = Context(
            cp.network, window.height + 1, window.anchor, state_hash(cp)
        )
        self.timing = timing
        self.quorum = cp.supply // 2 + 1
        self.weights = Counter()
        for a in cp.accounts:
            self.weights[a.identity.node] += a.balance
        self.leader = min(self.weights, key=lambda k: (-self.weights[k], k))
        self._choices = set()
        self._messages = {}
        self._delays = {}
        self.evidence = {}
        self._decided = None
        if window.blocks:
            self.register(window.blocks[0])

    def register(self, block: Block):
        digest = self.base.branch(0, block).tip
        self._choices.add(digest)
        return digest

    def accept_evidence(self, proof: Evidence):
        digest = proof.digest()
        self.receive(proof.first)
        self.receive(proof.second)
        self.evidence[digest] = proof

    def opinion_at(self, node):
        if node not in self.weights:
            raise ValueError("unknown representative")
        if node not in self._delays:
            self._delays[node] = (
                0
                if node == self.leader
                else self.timing.preference + self._draw(self.timing.jitter + 1)
            )
        return self._delays[node]

    def receive(self, msg: Ballot):
        if msg.context != self.context or msg.node not in self.weights:
            raise ValueError("wrong reference or representative")
        msg.check()
        bucket = self._messages.setdefault((msg.kind, msg.node), {})
        if msg.block in bucket:
            return
        if bucket:
            proof = Evidence(next(iter(bucket.values())), msg)
            self.evidence[proof.digest()] = proof
        bucket[msg.block] = msg

    def weight(self, kind, digest):
        if digest not in self._choices:
            return 0
        if kind == VOTE:
            return self.tally()[digest]
        return sum(
            self.weights[node]
            for (phase, node), bucket in self._messages.items()
            if phase == kind and digest in bucket
        )

    def tally(self):
        """One weight per representative with exactly one valid final choice."""
        counts = Counter()
        for (kind, node), bucket in self._messages.items():
            if kind != VOTE:
                continue
            valid = self._choices.intersection(bucket)
            if len(valid) == 1:
                counts[next(iter(valid))] += self.weights[node]
        return counts

    def winner(self):
        if self._decided is not None:
            return self._decided
        counts = self.tally()
        return next((d for d, weight in counts.items() if weight >= self.quorum), None)

    def preferred(self):
        # Experimental plurality policy. Conflicting opinions have no tie-breaking priority.
        supported = [d for d in self._choices if self.weight(OPINION, d)]
        if not supported:
            raise ValueError("no supported proposal")
        return min(supported, key=lambda d: (-self.weight(OPINION, d), d))

    def opinion(self, journal, node, secret, digest, elapsed):
        if (
            digest not in self._choices
            or not self.opinion_at(node) <= number(elapsed) < self.timing.maturity
        ):
            raise ValueError("proposal unavailable or outside opinion period")
        return self._publish(journal, node, secret, OPINION, digest)

    def vote(self, journal, node, secret, elapsed):
        if node not in self.weights or number(elapsed) < self.timing.maturity:
            raise ValueError("not eligible to vote")
        return self._publish(journal, node, secret, VOTE, self.preferred())

    def _publish(self, journal, node, secret, kind, digest):
        msg = journal._issue(Ballot(self.context, kind, node, digest), secret)
        self.receive(msg)
        return msg

    def advance(self, window: Window, elapsed: int):
        if number(elapsed) < self.timing.tally_at or window.branch(0) != self.base:
            raise ValueError("immature or wrong checkpoint")
        winner = self.winner()
        if winner is None:
            raise ValueError("consensus suspended")
        updated = window.advance_local(winner)
        self._decided = winner
        return updated
