"""Four overlapping heights on the lab's deterministic shared request stream."""

from collections import Counter
from dataclasses import replace
import json

from .block import Window, state_hash, transition
from .consensus import Ballot, Context

TURNS = 4
INTERVAL = 15000
TIP = "TIP4"


class Election:
    def __init__(self, window):
        self.window = window
        self.slot = window.blocks[-1].height
        self.final = len(window.blocks) == TURNS
        self.weights = Counter()
        for account in window.checkpoint.accounts:
            self.weights[account.identity.node] += account.balance
        self.quorum = window.checkpoint.supply // 2 + 1
        self.context = Context(
            window.checkpoint.network,
            self.slot,
            window.anchor,
            state_hash(window.checkpoint),
        )
        self.records = {}

    def ballot(self, pk):
        if pk not in self.weights:
            raise ValueError("unknown representative")
        return Ballot(self.context, TIP, pk, self.window.tip)

    def publish(self, journal, pk, sk):
        msg = journal._issue(self.ballot(pk), sk)
        self.records[pk] = msg.signature

    def accept(self, pk, signature):
        if self.records.get(pk) == signature:
            return
        replace(self.ballot(pk), signature=signature).check()
        self.records[pk] = signature

    @property
    def support(self):
        return sum(self.weights[k] for k in self.records)

    def finish(self, elapsed):
        if elapsed < INTERVAL:
            raise ValueError("turn still open")
        w = self.window
        if not self.final:
            return w
        if self.support < self.quorum:
            raise ValueError("consensus suspended")
        first, *rest = w.blocks
        cp = transition(w.checkpoint, first.messages, first.height, False)
        return Window(cp, first.height, first.digest(), tuple(rest))


class Pipeline:
    def __init__(self, initial, folder, db):
        self.initial = initial.blocks[0]
        self.window = initial.branch(0)
        self.folder = folder
        self.db = db
        self.registry = {
            a.identity.node: a.instance for a in initial.checkpoint.accounts
        }
        self.keys = {v: k for k, v in self.registry.items()}
        self.recent = {}
        db.execute(
            "CREATE TABLE IF NOT EXISTS tips(slot INTEGER PRIMARY KEY, digest TEXT, proof TEXT)"
        )
        for slot, digest, proof in db.execute("SELECT * FROM tips ORDER BY slot"):
            election = self.open()
            if slot != election.slot or digest != election.window.tip:
                raise ValueError("invalid tip history")
            self.receive(election, json.loads(proof))
            self.close(election, INTERVAL, replay=True)

    def open(self):
        from .lab import decode

        w = self.window
        slot = w.height + len(w.blocks) + 1
        path = self.folder / str(slot)
        if slot == 1:
            return Election(w.branch(0, self.initial))
        if not path.exists():
            return Election(w.append())
        candidate, rest = w.pack([decode(path)])
        if rest:
            raise ValueError("request exceeds block limit")
        return Election(candidate)

    def receive(self, election, rows):
        for name, sig in rows.items():
            election.accept(self.keys[name], bytes.fromhex(sig))

    def proof(self, election):
        return {self.registry[k]: v.hex() for k, v in election.records.items()}

    def close(self, election, elapsed, replay=False):
        if election.slot != self.window.height + len(self.window.blocks) + 1:
            raise ValueError("unexpected turn")
        updated = election.finish(elapsed)
        if not replay:
            with self.db:
                self.db.execute(
                    "INSERT INTO tips VALUES (?,?,?)",
                    (
                        election.slot,
                        election.window.tip,
                        json.dumps(self.proof(election)),
                    ),
                )
        self.window = updated
        self.recent[election.slot] = list(self.proof(election))
        self.recent.pop(election.slot - TURNS, None)
