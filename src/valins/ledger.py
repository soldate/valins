"""Pure local transitions. Callers supply a trusted initial checkpoint."""

import json
import re
from hashlib import sha384
from dataclasses import dataclass, replace
from .crypto import check_public, verify

MAX = 2**63 - 1


def number(n: int, minimum=0):
    if type(n) is not int or not minimum <= n <= MAX:
        raise ValueError("invalid integer or overflow")
    return n


def token(text: str):
    if type(text) is not str or not re.fullmatch(r"[a-z0-9._-]{1,128}", text):
        raise ValueError("invalid identifier")
    return text


@dataclass(frozen=True)
class Identity:
    name: str
    owner: bytes
    node: bytes

    def __post_init__(self):
        if type(self.name) is not str or not re.fullmatch(
            r"@[a-z][a-z0-9]{3,11}", self.name
        ):
            raise ValueError("invalid name")
        check_public(self.owner)
        check_public(self.node)
        if self.owner == self.node:
            raise ValueError("separate owner and node keys required")


@dataclass(frozen=True)
class Account:
    instance: str
    identity: Identity
    balance: int
    nonce: int = 0
    last_activity: int = 0

    def __post_init__(self):
        token(self.instance)
        number(self.balance, 1)
        number(self.nonce)
        number(self.last_activity)


@dataclass(frozen=True)
class Transfer:
    network: str
    source: str
    destination: str | Identity
    amount: int
    nonce: int
    timestamp_ms: int

    def canonical(self) -> bytes:
        d = self.destination
        target = (
            ["CREATE", d.name, d.owner.hex(), d.node.hex()]
            if isinstance(d, Identity)
            else ["CREDIT", token(d)]
        )
        values = [
            "VALINS",
            "1",
            "TRANSFER",
            token(self.network),
            token(self.source),
            target,
            str(number(self.amount, 1)),
            str(number(self.nonce, 1)),
            str(number(self.timestamp_ms)),
        ]
        return json.dumps(values, separators=(",", ":")).encode("ascii")

    def digest(self):
        return sha384(self.canonical()).hexdigest()

    def acceptance(self):
        return b"VALINS/1/ACCEPT/" + self.canonical()


@dataclass(frozen=True)
class ChangeRepresentative:
    network: str
    source: str
    node: bytes
    nonce: int
    timestamp_ms: int

    def canonical(self):
        check_public(self.node)
        return json.dumps(
            [
                "VALINS",
                "1",
                "CHANGE_REPRESENTATIVE",
                token(self.network),
                token(self.source),
                self.node.hex(),
                str(number(self.nonce, 1)),
                str(number(self.timestamp_ms)),
            ],
            separators=(",", ":"),
        ).encode("ascii")

    def digest(self):
        return sha384(self.canonical()).hexdigest()


@dataclass(frozen=True)
class Signed:
    transfer: Transfer | ChangeRepresentative
    signature: bytes
    acceptance: bytes = b""


@dataclass(frozen=True)
class Policy:
    developer: Identity
    due: int = 0

    def __post_init__(self):
        number(self.due)


@dataclass(frozen=True)
class Checkpoint:
    network: str
    accounts: tuple[Account, ...]
    policy: Policy | None = None

    def __post_init__(self):
        token(self.network)
        if type(self.accounts) is not tuple:
            raise ValueError("immutable accounts required")
        size = len(self.accounts)
        if (
            len({a.instance for a in self.accounts}) != size
            or len({a.identity.name for a in self.accounts}) != size
        ):
            raise ValueError("duplicate account")
        if self.policy and any(
            a.identity.name == self.policy.developer.name
            and a.identity.owner != self.policy.developer.owner
            for a in self.accounts
        ):
            raise ValueError("reserved developer identity")
        number(self.supply, 1)

    @property
    def supply(self):
        return sum(a.balance for a in self.accounts)

    def resolve(self, name: str) -> Account:
        for account in self.accounts:
            if account.identity.name == name:
                return account
        raise ValueError("unknown account name")

    def propose(self, *messages: Signed):
        return validate(self, messages)


@dataclass(frozen=True)
class View:
    checkpoint: Checkpoint
    messages: tuple[Signed, ...]

    def available(self, instance: str):
        balance = next(
            (a.balance for a in self.checkpoint.accounts if a.instance == instance), 0
        )
        return balance - sum(
            m.transfer.amount
            for m in self.messages
            if isinstance(m.transfer, Transfer) and m.transfer.source == instance
        )

    def incoming(self, instance: str):
        return sum(
            m.transfer.amount
            for m in self.messages
            if isinstance(m.transfer, Transfer)
            and destination_id(m.transfer) == instance
        )

    def consolidate(self, height=None):
        # Never trust an externally constructed view.
        checked = validate(self.checkpoint, self.messages)
        return _apply(checked, height)


def destination_id(t: Transfer):
    return t.destination if isinstance(t.destination, str) else t.digest()


def validate(cp: Checkpoint, messages: tuple[Signed, ...]) -> View:
    messages = tuple(messages)
    original = {a.instance: a for a in cp.accounts}
    names = {a.identity.name for a in cp.accounts}
    remaining = {i: a.balance for i, a in original.items()}
    nonces = {i: a.nonce for i, a in original.items()}
    representatives = {i: a.identity.node for i, a in original.items()}
    created = set()
    for m in messages:
        t = m.transfer
        payload = t.canonical()
        if t.network != cp.network or t.source not in original:
            raise ValueError("wrong network or unknown source")
        verify(original[t.source].identity.owner, payload, m.signature)
        if t.nonce != nonces[t.source] + 1:
            raise ValueError("unexpected nonce")
        nonces[t.source] = t.nonce
        if isinstance(t, ChangeRepresentative):
            if (
                t.node in (representatives[t.source], original[t.source].identity.owner)
                or m.acceptance != b""
            ):
                raise ValueError("invalid representative")
            representatives[t.source] = t.node
            continue
        remaining[t.source] = number(remaining[t.source] - t.amount)
        d = t.destination
        if isinstance(d, Identity):
            if d.name in names or t.digest() in original or t.digest() in created:
                raise ValueError("duplicate creation")
            verify(d.node, t.acceptance(), m.acceptance)
            names.add(d.name)
            created.add(t.digest())
        elif d not in original or m.acceptance != b"":
            raise ValueError("invalid credit")
    return View(cp, tuple(messages))


def _apply(view: View, height):
    cp = view.checkpoint
    activity = {a.instance: a.last_activity for a in cp.accounts}
    identities = {a.instance: a.identity for a in cp.accounts}
    nonces = {a.instance: a.nonce for a in cp.accounts}
    balances = {a.instance: a.balance for a in cp.accounts}
    for m in view.messages:
        t = m.transfer
        nonces[t.source] = t.nonce
        if height is not None:
            activity[t.source] = height
        if isinstance(t, ChangeRepresentative):
            identities[t.source] = replace(identities[t.source], node=t.node)
            continue
        dest = destination_id(t)
        if isinstance(t.destination, Identity):
            identities[dest] = t.destination
            nonces[dest] = 0
            balances[dest] = 0
            activity[dest] = height or 0
        balances[t.source] -= t.amount
        balances[dest] = number(balances[dest] + t.amount)
    result = Checkpoint(
        cp.network,
        tuple(
            Account(i, identities[i], balances[i], nonces[i], activity[i])
            for i in sorted(balances)
            if balances[i]
        ),
        cp.policy,
    )
    if result.supply != cp.supply:
        raise ValueError("supply mismatch")
    return result
