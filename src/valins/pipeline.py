"""Weighted elections over independently reconstructed four-block paths."""

from collections import Counter
from dataclasses import replace
import json

from . import mesh
from .ledger import Transfer, Identity, RegisterName
from .block import Window, state_hash, transition
from .consensus import Ballot, Context, Evidence
from .mesh import admit, decode_request, encode_request, pending, prune

TURNS = 4
INTERVAL = 15000
TIP = "TIP4"


def path_of(w):
    return [[encode_request(m) for m in b.messages] for b in w.blocks]


def rebuild(base, path, initial, registry):
    if not isinstance(path, list) or not 1 <= len(path) <= TURNS:
        raise ValueError("invalid path")
    w = base.branch(0)
    for batch in path:
        w = w.append(*(decode_request(r) for r in mesh.records(batch)))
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
        self.refs = {}
        self.verified = {}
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
            CREATE TABLE IF NOT EXISTS pool(id TEXT PRIMARY KEY, raw TEXT, source TEXT);
            CREATE TABLE IF NOT EXISTS batches(id TEXT PRIMARY KEY, raw BLOB);
            CREATE TABLE IF NOT EXISTS confirmed(height INTEGER PRIMARY KEY, raw TEXT);
        """)
        if "source" not in {r[1] for r in db.execute("PRAGMA table_info(pool)")}:
            with db:
                db.execute("ALTER TABLE pool ADD COLUMN source TEXT")
                for key, raw in db.execute("SELECT id,raw FROM pool").fetchall():
                    source = decode_request(json.loads(raw)).transfer.source
                    db.execute("UPDATE pool SET source=? WHERE id=?", (source, key))
        db.execute("CREATE INDEX IF NOT EXISTS pool_source ON pool(source)")
        for slot, digest, proof in db.execute("SELECT * FROM tips ORDER BY slot"):
            election = self.open(replay=True)
            self.receive(election, json.loads(proof), replay=True)
            if slot != election.slot or digest != election.window.tip:
                raise ValueError("invalid tip history")
            self.close(election, INTERVAL, replay=True)
            if any(
                isinstance(batch, list)
                for _, path in json.loads(proof).values()
                for batch in path
            ):
                compact = self.manifest(election)
                with db:
                    db.execute(
                        "UPDATE tips SET proof=? WHERE slot=?",
                        (json.dumps(compact), slot),
                    )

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

            names = {a.identity.name for a in w.projected.accounts}
            owners = {a.identity.owner for a in w.projected.accounts}
            supply = w.projected.supply
            eligible = []
            for msg in map(decode_request, pending(self.db)):
                op = msg.transfer
                if not slot <= op.valid_until <= slot + 1:
                    continue
                account = accounts.get(op.source)
                if not account or op.nonce != account.nonce + 1:
                    continue
                if isinstance(op, RegisterName) and (
                    account.identity.name or op.amount > w.view.available(op.source)
                ):
                    continue
                if isinstance(op, Transfer):
                    if (
                        isinstance(op.destination, str)
                        and op.destination not in accounts
                    ):
                        continue
                    if op.amount > w.view.available(op.source):
                        continue
                eligible.append(msg)
            compatible = []
            sources = set()
            for msg in sorted(
                eligible,
                key=lambda m: mesh.rank(
                    accounts[m.transfer.source], slot, m.transfer.digest()
                ),
            ):
                op = msg.transfer
                if op.source in sources:
                    continue
                if isinstance(op, Transfer) and isinstance(op.destination, Identity):
                    if op.destination.owner in owners:
                        continue
                    owners.add(op.destination.owner)
                if isinstance(op, RegisterName):
                    if op.name in names or supply <= op.amount:
                        continue
                    supply -= op.amount
                    names.add(op.name)
                compatible.append(msg)
                sources.add(op.source)
            candidate, _ = w.pack(compatible)
        # Freeze the proposal before issuing the irrevocable signature.
        with self.db:
            self.db.execute(
                "INSERT INTO drafts VALUES (?,?)",
                (slot, json.dumps(path_of(candidate))),
            )
        return Election(candidate)

    def receive(self, election, rows, *, replay=False, download=None):
        if not isinstance(rows, dict) or len(rows) > len(self.keys):
            raise ValueError("invalid vote set")
        for name, row in rows.items():
            pk = self.keys[name]
            sig, refs = row
            if not isinstance(refs, list) or len(refs) != len(election.proposal.blocks):
                raise ValueError("invalid path length")
            signature = bytes.fromhex(sig)
            if election.records.get(pk) == signature and election.refs.get(pk) == refs:
                continue
            # Different signers often support exactly the same ordered batches.
            ref_key = (
                tuple(refs)
                if all(b is None or isinstance(b, str) for b in refs)
                else None
            )
            if ref_key in election.verified and pk not in election.records:
                election.accept(pk, signature, election.verified[ref_key])
                continue
            path = [
                (
                    mesh.load_batch(self.db, b, download)
                    if isinstance(b, str)
                    else mesh.records(b)
                )
                for b in refs
            ]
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
            if ref_key is not None:
                election.verified[ref_key] = w
            # A valid losing proposal may be the only copy of a payment we saw.
            if not replay and w is not election.proposal:
                for batch in path:
                    for record in batch:
                        try:
                            admit(
                                self.db,
                                self.window.checkpoint,
                                record,
                                self.registry,
                                election.slot + 1,
                            )
                        except ValueError:
                            continue

    def manifest(self, election):
        with self.db:
            for pk, w in election.paths.items():
                if pk not in election.refs:
                    election.refs[pk] = [
                        mesh.store_batch(self.db, b) for b in path_of(w)
                    ]
                    election.verified[tuple(election.refs[pk])] = w
        return {
            self.registry[k]: [v.hex(), election.refs[k]]
            for k, v in election.records.items()
        }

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
            proof = self.manifest(election)
            with self.db:
                self.db.execute(
                    "INSERT INTO tips VALUES (?,?,?)",
                    (
                        election.slot,
                        election.window.tip,
                        json.dumps(proof),
                    ),
                )
                if election.final:
                    record = path_of(election.window)[0]
                    if record:
                        self.db.execute(
                            "INSERT INTO confirmed VALUES (?,?)",
                            (updated.height, json.dumps(record)),
                        )
                prune(self.db, updated.checkpoint, election.slot + 1)
        self.window = updated
        self.recent = {
            block.digest(): [self.registry[k] for k in election.supporters(i)]
            for i, block in enumerate(election.window.blocks)
        }
