"""Pure local transitions. Callers supply a trusted initial checkpoint."""

import json
import re
from hashlib import sha384, sha256
from dataclasses import dataclass, replace
from .crypto import algorithm, check_public, verify

DAY = 5760
MAX_AGE = 30 * DAY
NAME_PRICE = 100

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
        if self.name != "" and (
            type(self.name) is not str
            or not re.fullmatch(r"@[a-z][a-z0-9]{3,11}", self.name)
        ):
            raise ValueError("invalid name")
        check_public(self.owner)
        check_public(self.node)
        if self.owner == self.node:
            raise ValueError("separate owner and node keys required")

    @property
    def address(self):
        return "v" + sha256(self.owner).hexdigest()

    @property
    def handle(self):
        return self.name or self.address

    def consent(self, network):
        if self.name:
            raise ValueError("Opening cannot assign a name")
        return json.dumps(
            [
                "VALINS",
                "1",
                "RECEIVE",
                token(network),
                self.owner.hex(),
                self.node.hex(),
            ],
            separators=(",", ":"),
        ).encode("ascii")


@dataclass(frozen=True)
class Account:
    instance: str
    identity: Identity
    balance: int
    nonce: int = 0
    weighted_height: int = 0
    zero_since: int | None = None

    def __post_init__(self):
        token(self.instance)
        number(self.balance)
        if self.balance == 0:
            number(self.zero_since)
        elif self.zero_since is not None:
            raise ValueError("funded account cannot expire")
        number(self.nonce)
        if (
            type(self.weighted_height) is not int
            or not 0 <= self.weighted_height <= MAX * self.balance
        ):
            raise ValueError("invalid weighted height")

    def priority(self, height):
        # Sum of centavo-heights, without rounding the mean after each deposit.
        return min(
            self.balance * MAX_AGE, max(0, self.balance * height - self.weighted_height)
        )

    @property
    def expires(self):
        if self.zero_since is not None:
            return self.zero_since + DAY * (365 if self.identity.name else 1)


@dataclass(frozen=True)
class Transfer:
    network: str
    source: str
    destination: str | Identity
    amount: int
    nonce: int
    timestamp_ms: int
    valid_until: int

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
            str(number(self.valid_until, 2)),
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
    valid_until: int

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
                str(number(self.valid_until, 2)),
            ],
            separators=(",", ":"),
        ).encode("ascii")

    def digest(self):
        return sha384(self.canonical()).hexdigest()


@dataclass(frozen=True)
class RegisterName:
    network: str
    source: str
    name: str
    nonce: int
    timestamp_ms: int
    valid_until: int
    amount = NAME_PRICE

    def canonical(self):
        if type(self.name) is not str or not re.fullmatch(
            r"@[a-z][a-z0-9]{3,11}", self.name
        ):
            raise ValueError(
                "Use @ e 4 a 12 letras minúsculas ou números, começando por letra."
            )
        return json.dumps(
            [
                "VALINS",
                "1",
                "REGISTER_NAME",
                token(self.network),
                token(self.source),
                self.name,
                str(NAME_PRICE),
                str(number(self.nonce, 1)),
                str(number(self.timestamp_ms)),
                str(number(self.valid_until, 2)),
            ],
            separators=(",", ":"),
        ).encode("ascii")

    def digest(self):
        return sha384(self.canonical()).hexdigest()


@dataclass(frozen=True)
class Signed:
    transfer: Transfer | ChangeRepresentative | RegisterName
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
            or len({a.identity.handle for a in self.accounts}) != size
            or len({a.identity.owner for a in self.accounts}) != size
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
            if name in (account.identity.handle, account.identity.address):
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
            if isinstance(m.transfer, (Transfer, RegisterName))
            and m.transfer.source == instance
        )

    def incoming(self, instance: str):
        return sum(
            m.transfer.amount
            for m in self.messages
            if isinstance(m.transfer, Transfer)
            and destination_id(m.transfer) == instance
        )

    def consolidate(self, height=1):
        number(height, 1)
        if len({m.transfer.source for m in self.messages}) != len(self.messages):
            raise ValueError("one outgoing operation per account per block")
        for msg in self.messages:
            check_window(msg.transfer, height)
        # Never trust an externally constructed view.
        checked = validate(self.checkpoint, self.messages)
        return _apply(checked, height)


def check_window(op, height):
    if not height <= number(op.valid_until, 2) <= height + 1:
        raise ValueError("Operação fora das duas alturas permitidas.")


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
    owners = {a.identity.owner for a in cp.accounts}
    registered = set()
    if cp.policy:
        names.add(cp.policy.developer.name)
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
        if isinstance(t, RegisterName):
            if (
                m.acceptance
                or t.name in names
                or original[t.source].identity.name
                or t.source in registered
            ):
                raise ValueError("Nome ocupado ou conta já nomeada.")
            names.add(t.name)
            registered.add(t.source)
            continue
        d = t.destination
        if isinstance(d, Identity):
            if (
                d.name
                or d.owner in owners
                or t.digest() in original
                or t.digest() in created
            ):
                raise ValueError("duplicate creation")
            n = algorithm.SIGNATURE_SIZE
            verify(d.owner, d.consent(cp.network), m.acceptance[:n])
            verify(d.node, t.acceptance(), m.acceptance[n:])
            owners.add(d.owner)
            created.add(t.digest())
        elif d == t.source or d not in original or m.acceptance != b"":
            raise ValueError("invalid credit")
    return View(cp, tuple(messages))


def _apply(view: View, height):
    cp = view.checkpoint
    scores = {a.instance: a.priority(height) for a in cp.accounts}
    identities = {a.instance: a.identity for a in cp.accounts}
    nonces = {a.instance: a.nonce for a in cp.accounts}
    balances = {a.instance: a.balance for a in cp.accounts}
    burned = 0
    zero = {a.instance: a.zero_since for a in cp.accounts}
    for m in view.messages:
        t = m.transfer
        nonces[t.source] = t.nonce
        scores[t.source] = 0
        if isinstance(t, ChangeRepresentative):
            identities[t.source] = replace(identities[t.source], node=t.node)
            continue
        balances[t.source] -= t.amount
        if isinstance(t, RegisterName):
            identities[t.source] = replace(identities[t.source], name=t.name)
            burned += NAME_PRICE
            continue
        dest = destination_id(t)
        if isinstance(t.destination, Identity):
            identities[dest] = t.destination
            nonces[dest] = 0
            balances[dest] = 0
            scores[dest] = 0
        balances[dest] = number(balances[dest] + t.amount)
    # Preserve the stored origin on unchanged balances, including empty blocks.
    unchanged = {
        a.instance: a.weighted_height
        for a in cp.accounts
        if a.balance == balances[a.instance] and a.nonce == nonces[a.instance]
    }
    result = Checkpoint(
        cp.network,
        tuple(
            Account(
                i,
                identities[i],
                balances[i],
                nonces[i],
                unchanged.get(i, balances[i] * height - scores[i]),
                (None if balances[i] else (zero[i] if zero[i] is not None else height)),
            )
            for i in sorted(balances)
        ),
        cp.policy,
    )
    if result.supply + burned != cp.supply:
        raise ValueError("supply mismatch")
    return expire(result, height)


def expire(cp, height):
    number(height)
    return replace(
        cp,
        accounts=tuple(
            a for a in cp.accounts if a.expires is None or a.expires > height
        ),
    )
