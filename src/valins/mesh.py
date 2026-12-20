"""Bounded signed requests for the isolated Docker laboratory."""

import json
from hashlib import sha384
import re

from .ledger import (
    ChangeRepresentative,
    Identity,
    RegisterName,
    Signed,
    Transfer,
    check_window,
)

MAX_PENDING = 1024
PAGE_SIZE = 32
MAX_BATCH_BYTES = 5 * 1024 * 1024
MAX_RECORD = 30000


def opening(record):
    tag, source, name, owner, node, amount, nonce, at, until, sig = record
    if tag != "CREATE":
        raise ValueError("Pedido inválido.")
    dest = Identity(name, bytes.fromhex(owner), bytes.fromhex(node))
    return Transfer("lab", source, dest, amount, nonce, at, until), bytes.fromhex(sig)


def encode_request(msg):
    op = msg.transfer
    if isinstance(op, RegisterName):
        return [
            "REGISTER_NAME",
            op.source,
            op.name,
            op.nonce,
            op.timestamp_ms,
            op.valid_until,
            msg.signature.hex(),
        ]
    if isinstance(op, ChangeRepresentative):
        return [
            op.source,
            op.node.hex(),
            op.nonce,
            op.timestamp_ms,
            op.valid_until,
            msg.signature.hex(),
        ]
    d = op.destination
    tail = [op.amount, op.nonce, op.timestamp_ms, op.valid_until, msg.signature.hex()]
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
    if record[0] == "REGISTER_NAME":
        _, source, name, nonce, at, until, sig = record
        op = RegisterName("lab", source, name, nonce, at, until)
    elif record[0] == "TRANSFER":
        _, source, destination, amount, nonce, at, until, sig = record
        op = Transfer("lab", source, destination, amount, nonce, at, until)
    else:
        source, node, nonce, at, until, sig = record
        op = ChangeRepresentative("lab", source, bytes.fromhex(node), nonce, at, until)
    return Signed(op, bytes.fromhex(sig))


def records(batch):
    """Read v0.13.1 singleton/empty blocks as well as lists of requests."""
    if batch is None:
        return []
    if not isinstance(batch, list):
        raise ValueError("invalid batch")
    if batch and not isinstance(batch[0], list):
        return [batch]
    return batch


def batch_raw(batch):
    raw = json.dumps(batch, separators=(",", ":")).encode("ascii")
    if len(raw) > MAX_BATCH_BYTES:
        raise ValueError("batch exceeds transport limit")
    return raw


def store_batch(db, batch):
    if not batch:
        return None
    raw = batch_raw(batch)
    key = sha384(raw).hexdigest()
    db.execute("INSERT OR IGNORE INTO batches VALUES (?,?)", (key, raw))
    return key


def load_batch(db, key, download=None):
    if not isinstance(key, str) or not re.fullmatch("[a-f0-9]{96}", key):
        raise ValueError("invalid batch reference")
    row = db.execute("SELECT raw FROM batches WHERE id=?", (key,)).fetchone()
    if row:
        raw = row[0]
    elif download:
        raw = batch_raw(download(key))
    else:
        raise ValueError("missing batch")
    if sha384(raw).hexdigest() != key:
        raise ValueError("wrong batch hash")
    return json.loads(raw)


def pending(db):
    return [json.loads(raw) for raw, in db.execute("SELECT raw FROM pool ORDER BY id")]


def inventory(db):
    return [key for key, in db.execute("SELECT id FROM pool ORDER BY id")]


def rank(account, height, key):
    return (-account.priority(height), key)


def admit(db, cp, record, registry, height):
    msg = decode_request(record)
    op = msg.transfer
    check_window(op, height)
    key = op.digest()
    raw = json.dumps(record)
    if db.execute("SELECT 1 FROM pool WHERE id=? AND raw=?", (key, raw)).fetchone():
        return key
    if db.execute(
        "SELECT 1 FROM pool WHERE source=? AND id<>?", (op.source, key)
    ).fetchone():
        raise ValueError("source already pending")
    if isinstance(op, ChangeRepresentative) and op.node not in registry:
        raise ValueError("unknown representative")
    if (
        isinstance(op, Transfer)
        and isinstance(op.destination, Identity)
        and op.destination.node not in registry
    ):
        raise ValueError("unknown representative")
    accounts = {a.instance: a for a in cp.accounts}
    if op.source not in accounts or op.nonce != accounts[op.source].nonce + 1:
        raise ValueError("unexpected source or nonce")
    cp.propose(msg)
    with db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT id FROM pool WHERE source=?", (op.source,)
        ).fetchone()
        if existing:
            if existing[0] == key:
                return key
            raise ValueError("source already pending")
        if db.execute("SELECT count(*) FROM pool").fetchone()[0] >= MAX_PENDING:
            worst = max(
                (
                    rank(accounts[src], height, digest)
                    if src in accounts
                    else (1, digest)
                )
                for src, digest in db.execute("SELECT source,id FROM pool")
            )
            if rank(accounts[op.source], height, key) >= worst:
                raise ValueError("queue full")
            db.execute("DELETE FROM pool WHERE id=?", (worst[1],))
        db.execute(
            "INSERT INTO pool(id,raw,source) VALUES (?,?,?)", (key, raw, op.source)
        )
    return key


def prune(db, cp, next_height):
    for key, raw in db.execute("SELECT id,raw FROM pool").fetchall():
        try:
            msg = decode_request(json.loads(raw))
            if msg.transfer.valid_until < next_height:
                raise ValueError("expired")
            cp.propose(msg)
        except ValueError:
            db.execute("DELETE FROM pool WHERE id=?", (key,))
