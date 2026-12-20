"""Isolated four-container experiment. Never expose this transport publicly."""

import json
import os
import re
import sqlite3
import sys
import time
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from . import wallet, mesh, peers, transport
from .mesh import opening
from .pipeline import Pipeline, INTERVAL, TURNS
from .block import Window, LIMIT, state_hash
from .consensus import Ballot, Round, Timing, Journal, OPINION, VOTE
from .crypto import keygen, sign, verify
from .issuance import quote
from .ledger import (
    ChangeRepresentative,
    Policy,
    RegisterName,
    expire,
    Account,
    Identity,
    Checkpoint,
    Transfer,
    Signed,
)

NAMES = ("n1", "n2", "n3", "n4")
HANDLES = ("@joao", "@anap", "@bianca", "@leon")
CLOCK = Timing(1000, 100, 150)
PAY = Transfer("lab", "n1", "n2", 100, 1, 1, 2)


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
    (root / "wallet").mkdir(exist_ok=True)
    (root / "requests").mkdir(exist_ok=True)
    for name, (_, sk) in zip(NAMES, owners):
        (root / "wallet" / name).write_bytes(sk)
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
            n,
            Identity(HANDLES[NAMES.index(n)], bytes.fromhex(owner), bytes.fromhex(key)),
            10000,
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
    large = path.startswith(("/batch/", "/ledger/"))
    with closing(HTTPConnection(host, 8080, timeout=3 if large else 0.6)) as conn:
        conn.request("GET", path)
        return transport.read(conn.getresponse(), path)


def fetch_requests(host, keys, request=fetch):
    if not isinstance(keys, list) or len(keys) > mesh.MAX_PENDING:
        raise ValueError("invalid pool")
    for i in range(0, len(keys), mesh.PAGE_SIZE):
        page = keys[i : i + mesh.PAGE_SIZE]
        if not all(
            isinstance(k, str) and re.fullmatch("[0-9a-f]{96}", k) for k in page
        ):
            raise ValueError("invalid request id")
        rows = request(host, "/pool/" + ",".join(page))
        if not isinstance(rows, list) or len(rows) > len(page):
            raise ValueError("invalid request page")
        for record in rows:
            if mesh.decode_request(record).transfer.digest() not in page:
                raise ValueError("unexpected request")
            yield record


def pending_requests(host):
    return fetch_requests(host, fetch(host, "/pending"))


def peer_data(server, path):
    status, live = server.snapshot
    if path == "/pending" and status.get("mesh"):
        with closing(sqlite3.connect(server.store)) as db:
            data = mesh.inventory(db)
    elif path.startswith("/pool/") and status.get("mesh"):
        keys = path[6:].split(",")
        if len(keys) > mesh.PAGE_SIZE or not all(
            re.fullmatch("[0-9a-f]{96}", k) for k in keys
        ):
            raise ValueError("bad pool query")
        with closing(sqlite3.connect(server.store)) as db:
            placeholders = ",".join("?" for _ in keys)
            data = [
                json.loads(raw)
                for raw, in db.execute(
                    f"SELECT raw FROM pool WHERE id IN ({placeholders})", keys
                )
            ]
    elif re.fullmatch("/batch/[0-9a-f]{96}", path) and status.get("mesh"):
        with closing(sqlite3.connect(server.store)) as db:
            try:
                data = mesh.load_batch(db, path[7:])
            except ValueError:
                raise ValueError("unknown path")
    elif re.fullmatch(r"/ledger/[0-9]{1,12}", path) and status.get("mesh"):
        with closing(sqlite3.connect(server.store)) as db:
            data = [
                [h, json.loads(raw)]
                for h, raw in db.execute(
                    "SELECT height,raw FROM confirmed WHERE height>? AND height<=? ORDER BY height LIMIT 1",
                    (int(path.split("/")[-1]), status["height"]),
                )
            ]
    elif path.startswith("/tip/") and "slot" in status:
        slot = path[5:]
        if not re.fullmatch("[0-9]{1,12}", slot):
            raise ValueError("unknown path")
        slot = int(slot)
        data = dict(archived=False, rows=live if slot == status["slot"] else {})
        if slot == status["slot"]:
            with closing(sqlite3.connect(server.store)) as db:
                data["pool"] = mesh.inventory(db)
        if slot < status["slot"]:
            with closing(sqlite3.connect(server.store)) as db:
                row = db.execute(
                    "SELECT proof FROM tips WHERE slot=?", (slot,)
                ).fetchone()
                if row:
                    data = dict(archived=True, rows=json.loads(row[0]))
    else:
        raise ValueError("unknown route")
    return data


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path not in ("/accept", "/submit"):
            return self.send_error(404)
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= mesh.MAX_RECORD:
                raise ValueError
            record = json.loads(self.rfile.read(size))
            if self.path == "/submit":
                status = self.server.snapshot[0]
                if not status.get("mesh") or not status["height"] or status["warning"]:
                    raise ValueError
                op = mesh.decode_request(record).transfer
                if op.source in status.get("in_flight", {}):
                    raise ValueError("source in voting")
                with closing(sqlite3.connect(self.server.store)) as db:
                    digest = mesh.admit(
                        db,
                        self.server.checkpoint,
                        record,
                        self.server.registry,
                        status["slot"] + 1,
                    )
                result = json.dumps(
                    dict(
                        id=digest, height=status["slot"] + 1, valid_until=op.valid_until
                    )
                ).encode()
            else:
                result = accept_opening(
                    self.server.checkpoint, self.server.pk, self.server.sk, record
                )
        except (TypeError, ValueError, IndexError, KeyError):
            return self.send_error(400)
        self.send_response(200)
        self.send_header("Content-Length", str(len(result)))
        self.end_headers()
        self.wfile.write(result)

    def do_GET(self):
        status, live = self.server.snapshot
        data = status
        if self.path != "/" and status.get("mesh"):
            try:
                data = peer_data(self.server, self.path)
            except ValueError:
                return self.send_error(404)
        elif self.path != "/":
            if "slot" in status:
                return self.send_error(404)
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
        mime, body = transport.response(self.path, data)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def encode(msg):
    return [msg.kind, msg.node.hex(), msg.signature.hex(), msg.block]


def balances(w):
    return {a.instance: a.balance for a in w.checkpoint.accounts}


def cents(value):
    if not re.fullmatch(r"[0-9]{1,17}([,.][0-9]{1,2})?", value):
        raise ValueError("Use um valor positivo como 12,50.")
    whole, _, fraction = value.replace(",", ".").partition(".")
    amount = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if not amount:
        raise ValueError("O mínimo é 0,01 valim.")
    return amount


def accept_opening(cp, pk, sk, record):
    op, sig = opening(record[:-1])
    verify(
        op.destination.owner,
        op.destination.consent(cp.network),
        bytes.fromhex(record[-1]),
    )
    if op.destination.node != pk:
        raise ValueError("Representante incorreto.")
    payer = next((a for a in cp.accounts if a.instance == op.source), None)
    if (
        not payer
        or op.nonce != payer.nonce + 1
        or op.amount > payer.balance
        or any(a.identity.owner == op.destination.owner for a in cp.accounts)
    ):
        raise ValueError("Pedido incompatível com o saldo ou nome.")
    verify(payer.identity.owner, op.canonical(), sig)
    return sign(sk, op.acceptance())


def request_acceptance(host, record):
    with closing(HTTPConnection(host, 8080, timeout=3)) as conn:
        conn.request("POST", "/accept", json.dumps(record))
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("O representante recusou a abertura.")
        return response.read(5000)


def ledger_at(root, height, history=None):
    initial = genesis(root)
    cp = initial.checkpoint
    if height < 1:
        return cp
    folder = root / "requests"
    events = [(1, initial.blocks[0].messages[0])]
    for path in folder.iterdir():
        if path.name.isdecimal() and int(path.name) <= height:
            events.append((int(path.name), decode(path)))
    for h, msg in sorted(events, key=lambda e: e[0]):
        before = expire(cp, h - 1)
        cp = before.propose(msg).consolidate(h)
        if history is not None:
            history.append((h, before, cp, msg.transfer))
    return expire(cp, height)


def checked_ledger(root, status, history=None):
    if status.get("mesh"):
        cp = genesis(root).checkpoint
        cursor = 0
        while cursor < status["height"]:
            page = fetch(status["node"], f"/ledger/{cursor}")
            if not page:
                break
            for height, record in page:
                if height > status["height"]:
                    break
                if height <= cursor:
                    raise ValueError("invalid history")
                cursor = height
                batch = [mesh.decode_request(r) for r in mesh.records(record)]
                before = expire(cp, height - 1)
                cp = before.propose(*batch).consolidate(height)
                if history is not None:
                    history.extend((height, before, cp, m.transfer) for m in batch)
            if page[-1][0] > status["height"]:
                break
    else:
        cp = ledger_at(root, status["height"], history)
    cp = expire(cp, status["height"])
    if status.get("ledger") and status["ledger"] != state_hash(cp):
        raise ValueError("Histórico local divergente do nó. Interrompendo a operação.")
    return cp


def schedule(
    root,
    handle,
    peer,
    status,
    value=None,
    register=False,
    refresh=None,
    *,
    receipt_requested=False,
    authorization=None,
):
    initial = genesis(root).checkpoint
    cp = checked_ledger(root, status)
    account = cp.resolve(handle)
    handle = account.identity.handle
    if status["height"] < 1:
        raise ValueError("Aguarde o primeiro bloco.")
    if handle not in status["nonces"]:
        raise ValueError("Conta de origem inativa.")
    height = status.get("slot", status["height"]) + 2
    until = height
    nonce = status["nonces"][handle] + 1
    at = int(time.time() * 1000)
    if account.instance in status.get("in_flight", {}):
        raise FileExistsError
    if status.get("mesh") and any(
        mesh.decode_request(row).transfer.source == account.instance
        for row in pending_requests(status["node"])
    ):
        raise FileExistsError
    consent = b""
    if authorization is not None:
        at, signature, until = authorization
        if not height - 1 <= until <= height:
            raise ValueError("Prazo encerrado. Confira a operação novamente.")
    if register:
        if value is not None:
            raise ValueError("Registro não é transferência.")
        op = RegisterName(cp.network, account.instance, peer, nonce, at, until)
    elif value is None:
        if peer not in NAMES or status["representatives"][handle] == peer:
            raise ValueError("Escolha outro representante válido.")
        node = initial.accounts[NAMES.index(peer)].identity.node
        op = ChangeRepresentative(cp.network, account.instance, node, nonce, at, until)
    else:
        amount = cents(value)
        if amount > account.balance:
            raise ValueError("Saldo insuficiente.")
        if peer.startswith("valins1:"):
            identity, proof = wallet.read_code(peer)
            existing = next(
                (a for a in cp.accounts if a.identity.owner == identity.owner), None
            )
            if existing:
                destination = existing.instance
            else:
                host = next(
                    (
                        a.instance
                        for a in initial.accounts
                        if a.identity.node == identity.node
                    ),
                    None,
                )
                if not host:
                    raise ValueError("Representante de outra rede.")
                destination, consent = identity, proof
        else:
            destination = cp.resolve(peer).instance
        if destination == account.instance:
            raise ValueError("Escolha outra conta.")
        op = Transfer(
            cp.network, account.instance, destination, amount, nonce, at, until
        )
    if authorization is None:
        if account.instance in NAMES:
            sk = (root / "wallet" / account.instance).read_bytes()
        else:
            blob = wallet.find(
                root / "vault", wallet.fingerprint(account.identity.owner)
            )
            sk = wallet.unlock(blob, wallet.prompt())
        signature = sign(sk, op.canonical())
    verify(account.identity.owner, op.canonical(), signature)
    acceptance = b""
    if consent:
        request = mesh.encode_request(Signed(op, signature, consent))
        acceptance = consent + request_acceptance(host, request)
    msg = Signed(op, signature, acceptance)
    cp.propose(msg)
    fields = mesh.encode_request(msg)
    if status.get("mesh"):
        current = refresh() if refresh else status
        if current["ledger"] != status["ledger"] or current["warning"]:
            raise ValueError("O estado mudou. Confira os saldos.")
        preferred = current["representatives"][handle]
        for host in dict.fromkeys((preferred, current["node"])):
            try:
                with closing(HTTPConnection(host, 8080, timeout=3)) as conn:
                    conn.request("POST", "/submit", json.dumps(fields))
                    response = conn.getresponse()
                    if response.status != 200:
                        raise ValueError("Pedido recusado ou fila cheia.")
                    receipt = json.loads(response.read(1024))
                    if receipt["id"] != op.digest() or receipt["valid_until"] != until:
                        raise ValueError("Recibo inválido.")
                    return receipt if receipt_requested else receipt["height"]
            except (OSError, HTTPException):
                continue
        raise ValueError("Sem resposta. Confira o extrato antes de repetir.")
    target = root / "requests" / str(height)
    import fcntl

    with (target.parent / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if any(
            f.name.isdecimal() and int(f.name) > status["height"]
            for f in target.parent.iterdir()
        ):
            raise FileExistsError
        if refresh:
            current = refresh()
            if (
                current["height"] < status["height"]
                or current.get("ledger") != status.get("ledger")
                or current["nonces"] != status["nonces"]
                or current["balances"] != status["balances"]
            ):
                raise ValueError("O estado mudou. Confira os saldos.")
            height = current.get("slot", current["height"]) + 2
            target = target.with_name(str(height))
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(fields))
        os.replace(tmp, target)
    return height


def decode(path):
    return mesh.decode_request(json.loads(path.read_text()))


def requested(w, folder):
    if folder is None:
        return w
    path = folder / str(w.height + 1)
    if not path.exists():
        return w
    candidate, _ = w.branch(0).pack([decode(path)])
    for _ in range(LIMIT - 1):
        candidate = candidate.append()
    return candidate


def activity(cp, registry, last_seen, now, timeout=2 * CLOCK.tally_at / 1000):
    reps = {a.identity.handle: registry[a.identity.node] for a in cp.accounts}
    alerts = {
        name: f"Sem contato com {peer}. Confira a conexão ou escolha outro representante."
        for name, peer in reps.items()
        if now - last_seen[peer] >= timeout
    }
    return dict(
        representatives=reps,
        alerts=alerts,
        nonces={a.identity.handle: a.nonce for a in cp.accounts},
    )


def restore(db, w, folder=None):
    db.execute(
        "CREATE TABLE IF NOT EXISTS history(height INTEGER PRIMARY KEY,anchor TEXT,state TEXT,balances TEXT,votes TEXT)"
    )
    row = db.execute(
        "SELECT height,anchor,state,balances FROM history ORDER BY height DESC LIMIT 1"
    ).fetchone()
    if row:
        for height, anchor, state, raw, votes in db.execute(
            "SELECT * FROM history ORDER BY height"
        ):
            session = Session(requested(w, folder))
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


def block_view(session, registry, elapsed):
    """Local observations for the standard lab's single candidate, before commit."""
    r = session.round
    window = session.w
    block = window.blocks[0]
    operations = operations_for(window, block, registry)
    return dict(
        height=block.height,
        digest=session.digest,
        elapsed=elapsed,
        maturity=r.timing.maturity,
        tally=r.timing.tally_at,
        leader=registry[r.leader],
        operations=operations,
        opinions=[registry[k] for k in r.weights if session.signed(OPINION, k)],
        votes=[registry[k] for k in r.weights if session.signed(VOTE, k)],
        weights={label: str(r.weights.get(key, 0)) for key, label in registry.items()},
        support=str(r.weight(VOTE, session.digest)),
        quorum=str(r.quorum),
        supply=str(window.checkpoint.supply),
    )


def operations_for(window, block, registry):
    accounts = {a.instance: a.identity.handle for a in window.checkpoint.accounts}
    operations = []
    for message in block.messages:
        op = message.transfer
        if isinstance(op, RegisterName):
            operations.append(
                dict(
                    sender=accounts[op.source],
                    registration=op.name,
                    amount=str(op.amount),
                )
            )
        elif isinstance(op, ChangeRepresentative):
            operations.append(
                dict(sender=accounts[op.source], representative=registry[op.node])
            )
        else:
            dest = op.destination
            operations.append(
                dict(
                    sender=accounts[op.source],
                    receiver=(
                        dest.handle if isinstance(dest, Identity) else accounts[dest]
                    ),
                    amount=str(op.amount),
                )
            )
    return operations


def live_status(pipe, election, name, last_seen, elapsed, previous):
    w = election.window
    cp = w.checkpoint
    labels = pipe.registry
    weights = {v: election.weights[k] for k, v in labels.items()}

    support = election.support if election.final else 0
    stalled = election.final and elapsed >= INTERVAL and support < election.quorum
    opened = []
    for index, block in enumerate(w.blocks):
        turn = len(w.blocks) - index
        final = turn == TURNS
        signers = [labels[k] for k in election.supporters(index)]
        prior = pipe.recent.get(block.digest(), []) if final else signers
        opened.append(
            dict(
                height=block.height,
                digest=block.digest(),
                turn=turn,
                elapsed=(turn - 1) * INTERVAL + elapsed,
                maturity=(TURNS - 1) * INTERVAL,
                tally=TURNS * INTERVAL,
                operations=operations_for(w, block, labels),
                size=block.checked_size(),
                opinions=prior,
                votes=signers if final else [],
                weights={k: str(v) for k, v in weights.items()},
                support=str(support if final else 0),
                provisional=str(election.supports[index]),
                quorum=str(election.quorum),
                supply=str(cp.supply),
            )
        )
    return dict(
        **activity(cp, labels, last_seen, last_seen[name], 2 * INTERVAL / 1000),
        node=name,
        height=w.height,
        hash=w.anchor,
        ledger=state_hash(cp),
        balances={a.identity.handle: a.balance for a in cp.accounts},
        weights=weights,
        participating=(
            sum(election.weights[k] for k in election.records) if election.final else 0
        ),
        vote_weight=support,
        quorum=election.quorum,
        missing=max(0, election.quorum - support),
        warning=(
            "Confirmações suspensas neste nó. Aguarde mais votos." if stalled else None
        ),
        supply=cp.supply,
        phase=(
            "sem quórum" if stalled else "votação" if election.final else "em discussão"
        ),
        block=opened[0],
        last_block=previous,
        blocks=opened,
        slot=election.slot,
        mesh=True,
        candidates=len({w.tip for w in election.paths.values()}),
        conflicts=[labels[pk] for pk in election.evidence],
        in_flight={
            m.transfer.source: dict(
                id=m.transfer.digest(),
                height=b.height,
                valid_until=m.transfer.valid_until,
            )
            for b in w.blocks
            for m in b.messages
        },
    )


def run_pipeline(name, initial, journal, server, last_seen, links):
    pipe = Pipeline(initial, journal.db)
    previous = None
    start = time.monotonic()
    while True:
        election = pipe.open()
        server.checkpoint = pipe.window.checkpoint
        if server.pk in election.weights:
            election.publish(journal, server.pk, server.sk)
        attempted = {peer: set() for peer in NAMES}
        links.publish(election.slot, pipe.manifest(election), mesh.inventory(pipe.db))
        while True:
            archived_weight = 0
            for peer in NAMES:
                if peer == name:
                    continue
                try:
                    packet = links.packet(peer, election.slot)
                    if packet is None:
                        continue
                    rows = packet["rows"]
                    if not isinstance(rows, dict):
                        continue
                    pipe.receive(
                        election,
                        rows,
                        download=lambda k: links.fetch(peer, f"/batch/{k}"),
                    )
                    pipe.manifest(election)
                    known = set(mesh.inventory(pipe.db))
                    ids = packet.get("pool", [])[: mesh.MAX_PENDING]
                    attempted[peer].intersection_update(ids)
                    missing = [
                        k for k in ids if k not in known and k not in attempted[peer]
                    ][: mesh.PAGE_SIZE]
                    for record in fetch_requests(peer, missing, links.fetch):
                        try:
                            mesh.admit(
                                pipe.db,
                                pipe.window.checkpoint,
                                record,
                                pipe.registry,
                                election.slot + 1,
                            )
                        except (TypeError, ValueError, IndexError):
                            continue
                    attempted[peer].update(missing)
                    last_seen[peer] = time.monotonic()
                    if packet["archived"] is True:
                        archived_weight += election.weights[pipe.keys[peer]]
                except (
                    OSError,
                    HTTPException,
                    ValueError,
                    TypeError,
                    KeyError,
                    IndexError,
                ):
                    continue
            now = last_seen[name] = time.monotonic()
            elapsed = int((now - start) * 1000)
            status = live_status(pipe, election, name, last_seen, elapsed, previous)
            proof = pipe.manifest(election)
            status["peers"] = links.publish(
                election.slot, proof, mesh.inventory(pipe.db)
            )
            server.snapshot = (status, proof)
            if (elapsed >= INTERVAL or archived_weight >= election.quorum) and (
                not election.final or election.support >= election.quorum
            ):
                pipe.close(election, max(elapsed, INTERVAL))
                if election.final:
                    previous = status["block"]
                    print(
                        f"{name} altura={pipe.window.height} hash={pipe.window.anchor}",
                        flush=True,
                    )
                start = (
                    start + INTERVAL / 1000
                    if INTERVAL <= elapsed < INTERVAL + 1500
                    else now
                )
                break
            time.sleep(0.25)


def serve(name, root):
    folder = root / name
    initial = genesis(root, os.getenv("VALINS_MONETARY") == "1")
    pk = initial.checkpoint.accounts[NAMES.index(name)].identity.node
    sk = (folder / "secret.key").read_bytes()
    verify(pk, b"lab", sign(sk, b"lab"))
    journal = Journal(folder / "lab.sqlite")
    requests = root / "requests"
    registry = {a.identity.node: a.instance for a in initial.checkpoint.accounts}
    last_seen = {peer: time.monotonic() for peer in NAMES}
    w = restore(journal.db, initial, requests) if initial.checkpoint.policy else initial
    server = ThreadingHTTPServer(("", 8080), Handler)
    server.checkpoint, server.pk, server.sk = w.checkpoint, pk, sk
    server.registry = registry
    server.store = folder / "lab.sqlite"
    server.snapshot = ({"height": w.height}, [])
    Thread(target=server.serve_forever, daemon=True).start()
    if not initial.checkpoint.policy:
        links = peers.Links(root, name, NAMES)
        links.start(lambda path: peer_data(server, path))
        return run_pipeline(name, initial, journal, server, last_seen, links)
    last_block = None
    while True:
        session = Session(requested(w, requests))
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
            if (
                pk in r.weights
                and r.opinion_at(pk) <= elapsed < CLOCK.maturity
                and not session.signed(OPINION, pk)
            ):
                session.accept(encode(r.opinion(journal, pk, sk, choice, elapsed)))
            if (
                pk in r.weights
                and elapsed >= CLOCK.maturity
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
                    last_seen[peer] = time.monotonic()
                    archived |= packet["archived"] is True
                except (
                    OSError,
                    HTTPException,
                    ValueError,
                    TypeError,
                    KeyError,
                    IndexError,
                ):
                    continue
            last_seen[name] = time.monotonic()
            support = max(r.tally().values(), default=0)
            stalled = elapsed >= CLOCK.tally_at and support < r.quorum
            status = dict(
                **activity(w.checkpoint, registry, last_seen, last_seen[name]),
                node=name,
                height=w.height,
                hash=w.anchor,
                ledger=state_hash(w.checkpoint) if not w.checkpoint.policy else None,
                balances={a.identity.handle: a.balance for a in w.checkpoint.accounts},
                weights={peer: r.weights.get(key, 0) for key, peer in registry.items()},
                participating=sum(r.tally().values()),
                vote_weight=support,
                quorum=r.quorum,
                missing=max(0, r.quorum - support),
                warning=(
                    "Confirmações suspensas neste nó. Aguarde mais votos."
                    if stalled
                    else None
                ),
                issue_due=w.checkpoint.policy.due if w.checkpoint.policy else None,
                quote_cents=price,
                supply=w.checkpoint.supply,
                phase=(
                    "sem quórum"
                    if stalled
                    else (
                        "coletando votos"
                        if elapsed >= CLOCK.maturity
                        else "em discussão"
                    )
                ),
            )
            if w.checkpoint.policy is None:
                status["block"] = block_view(session, registry, elapsed)
                status["last_block"] = last_block
            server.checkpoint = w.checkpoint
            server.snapshot = (status, list(session.records.values()))
            if session.ready() and (elapsed >= CLOCK.tally_at or archived):
                w = session.commit(journal.db)
                last_block = status.get("block")
                print(
                    f"{name} altura={w.height} hash={w.anchor} saldos={balances(w)}",
                    flush=True,
                )
                break
            time.sleep(0.25)


def latest_status():
    snapshots = []
    for host in NAMES:
        try:
            status = fetch(host, "/")
            if "nonces" in status:
                snapshots.append(status)
        except (OSError, HTTPException, ValueError):
            continue
    if not snapshots:
        raise ValueError("nenhum nó disponível")
    latest = max(snapshots, key=lambda s: s["height"])
    if any(
        s["height"] == latest["height"] and s["hash"] != latest["hash"]
        for s in snapshots
    ):
        raise ValueError("históricos divergentes")
    return latest


def statement(root, handle, status):
    history = []
    cp = checked_ledger(root, status, history)
    account = cp.resolve(handle)
    print(
        handle,
        "saldo em centavos",
        account.balance,
        "altura",
        status["height"],
        "carteira",
        wallet.fingerprint(account.identity.owner)[:12],
    )
    for h, before, after, op in history:
        if isinstance(op, RegisterName):
            if op.source == account.instance:
                print(h, "registro", op.name, "−100 centavos")
            continue
        if isinstance(op, ChangeRepresentative):
            if op.source == account.instance:
                print(h, "troca de representante")
            continue
        dest = op.digest() if isinstance(op.destination, Identity) else op.destination
        if account.instance in (op.source, dest):
            sender = next(
                a.identity.handle for a in before.accounts if a.instance == op.source
            )
            receiver = next(
                a.identity.handle for a in after.accounts if a.instance == dest
            )
            print(h, sender, "→", receiver, op.amount, "centavos")


def run_wallet(root, command, args):
    vault = root / "vault"
    if command == "criar":
        password = wallet.prompt()
        if password != wallet.prompt("Repita a senha: "):
            raise ValueError("Senhas diferentes.")
        print("Carteira", wallet.store(vault, wallet.create(password))[:12])
    elif command == "receber":
        if args[1] not in NAMES:
            raise ValueError("Escolha n1, n2, n3 ou n4.")
        node = genesis(root).checkpoint.accounts[NAMES.index(args[1])].identity.node
        blob = wallet.find(vault, args[0])
        print(
            "Endereço", "v" + wallet.fingerprint(wallet.public(blob)), file=sys.stderr
        )
        print(wallet.receive_code(blob, wallet.prompt(), node))
    elif command == "carteiras":
        for path in sorted(vault.iterdir()):
            if re.fullmatch("[0-9a-f]{64}", path.name):
                print(path.name[:12])
    elif command == "conferir":
        blob = wallet.find(vault, args[0])
        wallet.unlock(blob, wallet.prompt())
        print("Senha e carteira conferidas.")
    elif command == "backup":
        sys.stdout.buffer.write(wallet.find(vault, args[0]))
    elif command == "restaurar":
        print(
            "Carteira", wallet.store(vault, sys.stdin.buffer.read(wallet.SIZE + 1))[:12]
        )
    elif command == "extrato":
        statement(root, args[0], latest_status())
    else:
        receipt = schedule(
            root,
            args[0],
            args[1],
            latest_status(),
            args[2] if command == "pagar" else None,
            command == "nome",
            latest_status,
            receipt_requested=True,
        )
        print(
            f"Pedido {receipt['id']} pendente. Última altura válida #{receipt['valid_until']}. Confira o extrato após esse checkpoint antes de repetir."
        )


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "init":
        initialize(Path("/"))
        peers.provision(Path("/"), NAMES)
    elif command == "status":
        print(json.dumps(fetch("localhost", "/"), ensure_ascii=False))
    elif command in (
        "trocar",
        "pagar",
        "criar",
        "conferir",
        "carteiras",
        "receber",
        "nome",
        "backup",
        "restaurar",
        "extrato",
    ):
        try:
            run_wallet(Path("/"), command, sys.argv[2:])
        except FileExistsError:
            raise SystemExit("Já existe um pedido pendente. Aguarde a consolidação.")
        except (OSError, HTTPException, ValueError) as exc:
            raise SystemExit(str(exc))
    elif command in NAMES:
        serve(command, Path("/"))
    else:
        raise SystemExit("invalid lab command")
