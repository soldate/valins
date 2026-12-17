"""Isolated four-container experiment. Never expose this transport publicly."""

import json
import os
import sqlite3
import sys
import time
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from .block import Window, LIMIT, state_hash
from .consensus import Ballot, Round, Timing, Journal, OPINION, VOTE
from .crypto import keygen, sign, verify
from .issuance import quote
from .ledger import Policy, Account, Identity, Checkpoint, Transfer, Signed

NAMES = ("n1", "n2", "n3", "n4")
CLOCK = Timing(1000, 100, 150)
PAY = Transfer("lab", "n1", "n2", 100, 1, 1)


def initialize(root):
    path = root / "genesis" / "lab.json"
    keys = [root / name / "secret.key" for name in NAMES]
    if path.exists():
        data = json.loads(path.read_text())
        for key, public in zip(keys, data["nodes"], strict=True):
            verify(bytes.fromhex(public), b"lab", sign(key.read_bytes(), b"lab"))
        return
    if any(any(p.parent.iterdir()) for p in keys):
        raise RuntimeError("partial laboratory volumes, refusing to replace identities")
    os.umask(0o077)
    nodes = []
    for key in keys:
        pk, sk = keygen()
        key.write_bytes(sk)
        nodes.append(pk.hex())
    owners = [keygen() for _ in NAMES]
    path.write_text(
        json.dumps(
            dict(
                nodes=nodes,
                owners=[pk.hex() for pk, _ in owners],
                signature=sign(owners[0][1], PAY.canonical()).hex(),
            )
        )
    )


def genesis(root, monetary=False):
    data = json.loads((root / "genesis" / "lab.json").read_text())
    accounts = tuple(
        Account(
            n, Identity(n + "@lab", bytes.fromhex(owner), bytes.fromhex(key)), 10000
        )
        for n, owner, key in zip(NAMES, data["owners"], data["nodes"], strict=True)
    )
    policy = Policy(accounts[3].identity) if monetary else None
    w = Window(Checkpoint("lab", accounts, policy)).append(
        Signed(PAY, bytes.fromhex(data["signature"]))
    )
    for _ in range(LIMIT - 1):
        w = w.append()
    return w


def fetch(host, path):
    with closing(HTTPConnection(host, 8080, timeout=0.45)) as conn:
        conn.request("GET", path)
        return json.loads(conn.getresponse().read(150000))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        status, live = self.server.snapshot
        data = status
        if self.path != "/":
            height = self.path.removeprefix("/").strip()
            if not height.isdigit() or len(height) > 12:
                return self.send_error(404)
            data = []
            if int(height) == status["height"] + 1:
                data = live
            elif int(height) <= status["height"]:
                with closing(sqlite3.connect(self.server.store)) as db:
                    row = db.execute(
                        "SELECT votes FROM history WHERE height=?", (int(height),)
                    ).fetchone()
                    if row:
                        data = json.loads(row[0])
            data = {"archived": int(height) <= status["height"], "rows": data}
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def encode(msg):
    return [msg.kind, msg.node.hex(), msg.signature.hex(), msg.block]


def balances(w):
    return {a.instance: a.balance for a in w.checkpoint.accounts}


def restore(db, w):
    db.execute(
        "CREATE TABLE IF NOT EXISTS history(height INTEGER PRIMARY KEY,anchor TEXT,state TEXT,balances TEXT,votes TEXT)"
    )
    row = db.execute(
        "SELECT height,anchor,state,balances FROM history ORDER BY height DESC LIMIT 1"
    ).fetchone()
    if row and w.checkpoint.policy:
        for height, anchor, state, raw, votes in db.execute(
            "SELECT * FROM history ORDER BY height"
        ):
            session = Session(w)
            for record in json.loads(votes):
                session.accept(record)
            w = session.advance()
            if (height, anchor, state, json.loads(raw)) != (
                w.height,
                w.anchor,
                state_hash(w.checkpoint),
                balances(w),
            ):
                raise ValueError("invalid stored issuance history")
        return w
    if row:
        height, anchor, digest, raw = row
        # The only non-empty block in this fixture is the first payment.
        first = w.advance_local(w.blocks[0].digest())
        cp = first.checkpoint
        if state_hash(cp) != digest or balances(first) != json.loads(raw):
            raise ValueError("invalid stored checkpoint")
        w = Window(cp, height, anchor)
        for _ in range(LIMIT):
            w = w.append()
    return w


class Session:
    def __init__(self, w):
        self.w = w
        self.round = Round(w, CLOCK)
        self.digest = w.blocks[0].digest()
        self.records = {}
        self.candidates = {self.digest: w}
        if w.checkpoint.policy and not w.checkpoint.policy.due:
            alt = w.branch(0).append(*w.blocks[0].messages, issue=True)
            for _ in range(LIMIT - 1):
                alt = alt.append()
            self.candidates[self.round.register(alt.blocks[0])] = alt

    def choose(self, price):
        if price is not None and price > 100:
            return next(reversed(self.candidates))
        return self.digest

    def accept(self, row):
        if len(row) == 3:
            row = [*row, self.digest]
        kind, key, sig, digest = row
        if digest not in self.candidates:
            raise ValueError("unknown candidate")
        if kind not in (OPINION, VOTE) or type(key) != str or type(sig) != str:
            raise ValueError("invalid record")
        msg = Ballot(
            self.round.context,
            kind,
            bytes.fromhex(key),
            digest,
            bytes.fromhex(sig),
        )
        key = (kind, msg.node, digest)
        if key not in self.records:
            self.round.receive(msg)
            self.records[key] = encode(msg)

    def signed(self, kind, node):
        return any(k == kind and pk == node for k, pk, _ in self.records)

    def ready(self):
        return self.round.winner() is not None

    def advance(self):
        if not self.ready():
            raise ValueError("consensus suspended")
        return self.round.advance(
            self.candidates[self.round.winner()], CLOCK.tally_at
        ).append()

    def resume(self, journal, pk):
        rows = journal.db.execute(
            "SELECT kind,payload,signature FROM signed WHERE network=? AND height=? AND node=?",
            ("lab", self.w.height + 1, pk),
        )
        for kind, payload, sig in rows:
            self.accept([kind, pk.hex(), sig.hex(), json.loads(payload)[-1]])

    def commit(self, db):
        # Historical catch-up uses the same verified certificate as a live round.
        end = self.advance()
        proof = [row for row in self.records.values() if row[0] == VOTE]
        with db:
            db.execute(
                "INSERT INTO history VALUES (?,?,?,?,?)",
                (
                    end.height,
                    end.anchor,
                    state_hash(end.checkpoint),
                    json.dumps(balances(end)),
                    json.dumps(proof),
                ),
            )
        return end


def serve(name, root):
    folder = root / name
    initial = genesis(root, os.getenv("VALINS_MONETARY") == "1")
    pk = initial.checkpoint.accounts[NAMES.index(name)].identity.node
    sk = (folder / "secret.key").read_bytes()
    verify(pk, b"lab", sign(sk, b"lab"))
    journal = Journal(folder / "lab.sqlite")
    w = restore(journal.db, initial)
    server = ThreadingHTTPServer(("", 8080), Handler)
    server.store = folder / "lab.sqlite"
    server.snapshot = ({"height": w.height}, [])
    Thread(target=server.serve_forever, daemon=True).start()
    while True:
        session = Session(w)
        session.resume(journal, pk)
        price = (
            quote()
            if len(session.candidates) > 1 and not session.signed(OPINION, pk)
            else None
        )
        choice = session.choose(price)
        start = time.monotonic()
        r = session.round
        while True:
            elapsed = int((time.monotonic() - start) * 1000)
            if r.opinion_at(pk) <= elapsed < CLOCK.maturity and not session.signed(
                OPINION, pk
            ):
                session.accept(encode(r.opinion(journal, pk, sk, choice, elapsed)))
            if (
                elapsed >= CLOCK.maturity
                and not session.signed(VOTE, pk)
                and any(r.weight(OPINION, d) for d in session.candidates)
            ):
                session.accept(encode(r.vote(journal, pk, sk, elapsed)))
            archived = False
            for peer in NAMES:
                if peer == name:
                    continue
                try:
                    packet = fetch(peer, f"/{w.height+1}")
                    for row in packet["rows"]:
                        session.accept(row)
                    archived |= packet["archived"] is True
                except (OSError, HTTPException, ValueError, TypeError, KeyError):
                    continue
            status = dict(
                node=name,
                height=w.height,
                hash=w.anchor,
                balances=balances(w),
                participating=sum(r.tally().values()),
                vote_weight=max(r.weight(VOTE, d) for d in session.candidates),
                issue_due=w.checkpoint.policy.due if w.checkpoint.policy else None,
                quote_cents=price,
                supply=w.checkpoint.supply,
                phase=(
                    "sem maioria"
                    if elapsed >= CLOCK.tally_at
                    else (
                        "coletando votos"
                        if elapsed >= CLOCK.maturity
                        else "em discussão"
                    )
                ),
            )
            server.snapshot = (status, list(session.records.values()))
            if session.ready() and (elapsed >= CLOCK.tally_at or archived):
                w = session.commit(journal.db)
                print(
                    f"{name} altura={w.height} hash={w.anchor} saldos={balances(w)}",
                    flush=True,
                )
                break
            time.sleep(0.25)


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "init":
        initialize(Path("/"))
    elif command == "status":
        print(json.dumps(fetch("localhost", "/"), ensure_ascii=False))
    elif command in NAMES:
        serve(command, Path("/"))
    else:
        raise SystemExit("invalid lab command")
