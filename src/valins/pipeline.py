"""Weighted elections over independently reconstructed four-block paths."""

from collections import Counter
from dataclasses import replace
import json

from .block import Window, state_hash, transition
from .consensus import Ballot, Context, Evidence
from .mesh import admit, decode_request, encode_request, pending, prune

TURNS = 4
INTERVAL = 15000
TIP = "TIP4"


def path_of(w):
    return [encode_request(b.messages[0]) if b.messages else None for b in w.blocks]


def rebuild(base, path, initial, registry):
    if not isinstance(path, list) or not 1 <= len(path) <= TURNS:
        raise ValueError("invalid path")
    w = base.branch(0)
    for record in path:
        w = w.append(decode_request(record)) if record is not None else w.append()
        if w.blocks[-1].height == 1 and w.tip != initial.digest():
            raise ValueError("wrong first block")
        if any(a.identity.node not in registry for a in w.projected.accounts):
            raise ValueError("unknown representative")
    return w


class Election:
    def __init__(self, window):
        self.proposal = self.window = window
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
        self.paths = {}
        self.evidence = {}
        self.supports = [0] * len(window.blocks)

    def ballot(self, pk, w):
        if pk not in self.weights or len(w.blocks) != len(self.proposal.blocks):
            raise ValueError("unknown representative or wrong slot")
        return Ballot(self.context, TIP, pk, w.tip)

    def publish(self, journal, pk, sk):
        msg = journal._issue(self.ballot(pk, self.proposal), sk)
        self.accept(pk, msg.signature, self.proposal)

    def accept(self, pk, signature, w):
        incoming = replace(self.ballot(pk, w), signature=signature)
        incoming.check()
        if pk in self.records:
            if self.paths[pk].tip != w.tip:
                original = replace(
                    self.ballot(pk, self.paths[pk]), signature=self.records[pk]
                )
                self.evidence[pk] = Evidence(original, incoming)
                raise ValueError("conflicting signed tips")
            return
        self.records[pk] = signature
        self.paths[pk] = w
        # Count common ancestors together, even when descendants diverge.
        remaining = list(self.paths)
        for i in range(len(w.blocks)):
            totals = Counter()
            for voter in remaining:
                totals[self.paths[voter].blocks[i].digest()] += self.weights[voter]
            best = min(totals, key=lambda k: (-totals[k], k))
            self.supports[i] = totals[best]
            remaining = [
                v for v in remaining if self.paths[v].blocks[i].digest() == best
            ]
        self.window = self.paths[remaining[0]]

    @property
    def support(self):
        return self.supports[0]

    def supporters(self, index):
        digest = self.window.blocks[index].digest()
        return [
            pk for pk, w in self.paths.items() if w.blocks[index].digest() == digest
        ]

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
    def __init__(self, initial, db):
        self.initial = initial.blocks[0]
        self.window = initial.branch(0)
        self.db = db
        self.registry = {
            a.identity.node: a.instance for a in initial.checkpoint.accounts
        }
        self.keys = {v: k for k, v in self.registry.items()}
        self.recent = {}
        db.executescript("""
            CREATE TABLE IF NOT EXISTS tips(slot INTEGER PRIMARY KEY, digest TEXT, proof TEXT);
            CREATE TABLE IF NOT EXISTS conflicts(slot INTEGER, voter TEXT, evidence TEXT, PRIMARY KEY(slot,voter));
            CREATE TABLE IF NOT EXISTS drafts(slot INTEGER PRIMARY KEY, path TEXT);
            CREATE TABLE IF NOT EXISTS pool(id TEXT PRIMARY KEY, raw TEXT);
            CREATE TABLE IF NOT EXISTS confirmed(height INTEGER PRIMARY KEY, raw TEXT);
        """)
        for slot, digest, proof in db.execute("SELECT * FROM tips ORDER BY slot"):
            election = self.open(replay=True)
            self.receive(election, json.loads(proof), replay=True)
            if slot != election.slot or digest != election.window.tip:
                raise ValueError("invalid tip history")
            self.close(election, INTERVAL, replay=True)

    def open(self, replay=False):
        w = self.window
        slot = w.height + len(w.blocks) + 1
        row = self.db.execute(
            "SELECT path FROM drafts WHERE slot=?", (slot,)
        ).fetchone()
        if row:
            return Election(rebuild(w, json.loads(row[0]), self.initial, self.registry))
        if replay:
            raise ValueError("missing proposal")
        if slot == 1:
            candidate = w.branch(0, self.initial)
        else:
            accounts = {a.instance: a for a in w.projected.accounts}

            def priority(msg):
                op = msg.transfer
                a = accounts.get(op.source)
                return (
                    -(a.balance * (slot - a.last_activity)) if a else 0,
                    op.digest(),
                )

            for msg in sorted(map(decode_request, pending(self.db)), key=priority):
                try:
                    candidate = w.append(msg)
                    break
                except ValueError:
                    continue
            else:
                candidate = w.append()
        # Freeze the proposal before issuing the irrevocable signature.
        with self.db:
            self.db.execute(
                "INSERT INTO drafts VALUES (?,?)",
                (slot, json.dumps(path_of(candidate))),
            )
        return Election(candidate)

    def receive(self, election, rows, *, replay=False):
        if not isinstance(rows, dict) or len(rows) > len(self.keys):
            raise ValueError("invalid vote set")
        for name, row in rows.items():
            pk = self.keys[name]
            sig, path = row
            signature = bytes.fromhex(sig)
            if election.records.get(pk) == signature and path == path_of(
                election.paths[pk]
            ):
                continue
            if path == path_of(election.proposal):
                w = election.proposal
            else:
                w = rebuild(self.window, path, self.initial, self.registry)
            try:
                election.accept(pk, signature, w)
            except ValueError:
                if pk not in election.evidence:
                    raise
                with self.db:
                    self.db.execute(
                        "INSERT OR IGNORE INTO conflicts VALUES (?,?,?)",
                        (election.slot, name, election.evidence[pk].export()),
                    )
                continue
            # A valid losing proposal may be the only copy of a payment we saw.
            if not replay and w is not election.proposal:
                for record in path:
                    if record is not None:
                        try:
                            admit(
                                self.db, self.window.checkpoint, record, self.registry
                            )
                        except ValueError:
                            continue

    def proof(self, election):
        return {
            self.registry[k]: [v.hex(), path_of(election.paths[k])]
            for k, v in election.records.items()
        }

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
                if election.final:
                    record = path_of(election.window)[0]
                    if record is not None:
                        self.db.execute(
                            "INSERT INTO confirmed VALUES (?,?)",
                            (updated.height, json.dumps(record)),
                        )
                    prune(self.db, updated.checkpoint)
        self.window = updated
        self.recent = {
            block.digest(): [self.registry[k] for k in election.supporters(i)]
            for i, block in enumerate(election.window.blocks)
        }
