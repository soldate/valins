"""Bounded signed requests for the isolated Docker laboratory."""

import json

from .ledger import ChangeRepresentative, Identity, Signed, Transfer

MAX_PENDING = 16
MAX_RECORD = 24000


def opening(record):
    tag, source, name, owner, node, amount, nonce, at, sig = record
    if tag != "CREATE":
        raise ValueError("Pedido inválido.")
    dest = Identity(name, bytes.fromhex(owner), bytes.fromhex(node))
    return Transfer("lab", source, dest, amount, nonce, at), bytes.fromhex(sig)


def encode_request(msg):
    op = msg.transfer
    if isinstance(op, ChangeRepresentative):
        return [
            op.source,
            op.node.hex(),
            op.nonce,
            op.timestamp_ms,
            msg.signature.hex(),
        ]
    d = op.destination
    tail = [op.amount, op.nonce, op.timestamp_ms, msg.signature.hex()]
    if isinstance(d, Identity):
        return [
            "CREATE",
            op.source,
            d.name,
            d.owner.hex(),
            d.node.hex(),
            *tail,
            msg.acceptance.hex(),
        ]
    return ["TRANSFER", op.source, d, *tail]


def decode_request(record):
    if (
        not isinstance(record, list)
        or not record
        or len(json.dumps(record)) > MAX_RECORD
    ):
        raise ValueError("invalid request size")
    if record[0] == "CREATE":
        op, sig = opening(record[:-1])
        return Signed(op, sig, bytes.fromhex(record[-1]))
    if record[0] == "TRANSFER":
        _, source, destination, amount, nonce, at, sig = record
        op = Transfer("lab", source, destination, amount, nonce, at)
    else:
        source, node, nonce, at, sig = record
        op = ChangeRepresentative("lab", source, bytes.fromhex(node), nonce, at)
    return Signed(op, bytes.fromhex(sig))


def pending(db):
    return [json.loads(raw) for raw, in db.execute("SELECT raw FROM pool ORDER BY id")]


def admit(db, cp, record, registry):
    msg = decode_request(record)
    op = msg.transfer
    key = op.digest()
    raw = json.dumps(record)
    if db.execute("SELECT 1 FROM pool WHERE id=? AND raw=?", (key, raw)).fetchone():
        return key
    if isinstance(op, ChangeRepresentative) and op.node not in registry:
        raise ValueError("unknown representative")
    if (
        isinstance(op, Transfer)
        and isinstance(op.destination, Identity)
        and op.destination.node not in registry
    ):
        raise ValueError("unknown representative")
    cp.propose(msg)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT count(*) FROM pool").fetchone()[0] >= MAX_PENDING:
            raise ValueError("queue full")
        db.execute("INSERT OR IGNORE INTO pool VALUES (?,?)", (key, raw))
    return key


def prune(db, cp):
    for key, raw in db.execute("SELECT id,raw FROM pool").fetchall():
        try:
            cp.propose(decode_request(json.loads(raw)))
        except ValueError:
            db.execute("DELETE FROM pool WHERE id=?", (key,))
