"""Deterministic local blocks and an immutable, bounded provisional branch."""

from dataclasses import dataclass, field, replace
from hashlib import sha384
import json
import re

from .ledger import Account, Checkpoint, Signed, View, number

LIMIT = 6
MAX_BLOCK_BYTES = 2 * 1024 * 1024
ISSUE_DELAY = 1440


def _hash(kind, *fields):
    payload = json.dumps(["VALINS", "1", kind, *fields], separators=(",", ":"))
    return sha384(payload.encode("ascii")).hexdigest()


def state_hash(cp: Checkpoint):
    rows = [
        [
            a.instance,
            a.identity.name,
            a.identity.owner.hex(),
            a.identity.node.hex(),
            str(a.balance),
            str(a.nonce),
            str(a.weighted_height),
            *([str(a.zero_since)] if a.zero_since is not None else []),
        ]
        for a in sorted(cp.accounts, key=lambda a: a.instance)
    ]
    if cp.policy:
        dev = cp.policy.developer
        return _hash(
            "STATE",
            cp.network,
            rows,
            [
                "ISSUE_1_PERCENT",
                str(ISSUE_DELAY),
                dev.name,
                dev.owner.hex(),
                dev.node.hex(),
                str(cp.policy.due),
            ],
        )
    return _hash("STATE", cp.network, rows)


def transition(cp, messages, height, issue):
    """Apply transfers first. A proposal only changes the projected schedule."""
    if type(issue) is not bool:
        raise ValueError("invalid emission flag")
    result = cp.propose(*messages).consolidate(height)
    policy = result.policy
    if issue:
        if not policy or policy.due or result.supply < 100:
            raise ValueError("issuance unavailable")
        number(result.supply + result.supply // 100)
        return replace(result, policy=replace(policy, due=height + ISSUE_DELAY))
    if not policy or not policy.due or height < policy.due:
        return result
    if height != policy.due:
        raise ValueError("overdue issuance")
    budget = result.supply // 100
    residual = budget - sum(a.balance // 100 for a in result.accounts)
    accounts = []
    for a in result.accounts:
        bonus = a.balance // 100
        if (
            a.identity.name == policy.developer.name
            and a.identity.owner == policy.developer.owner
        ):
            bonus += residual
            residual = 0
        accounts.append(
            replace(
                a,
                balance=a.balance + bonus,
                weighted_height=(
                    (a.balance + bonus) * height - a.priority(height)
                    if bonus
                    else a.weighted_height
                ),
                zero_since=None if bonus else a.zero_since,
            )
        )
    if residual:
        instance = _hash("RESIDUE", state_hash(result), str(height))
        accounts.append(
            Account(
                instance, policy.developer, residual, weighted_height=height * residual
            )
        )
    return replace(
        result,
        accounts=tuple(sorted(accounts, key=lambda a: a.instance)),
        policy=replace(policy, due=0),
    )


def _message_size(msg):
    return 12 + len(msg.transfer.canonical()) + len(msg.signature) + len(msg.acceptance)


def _order(message):
    return message.transfer.timestamp_ms, message.transfer.digest()


@dataclass(frozen=True)
class Block:
    network: str
    height: int
    previous: str
    messages: tuple[Signed, ...]
    result: str
    issue: bool = False

    def checked_size(self):
        """Count a length-prefixed header and three binary fields per operation."""
        header = [
            "VALINS",
            "1",
            "BLOCK",
            self.network,
            str(number(self.height, 1)),
            self.previous,
            self.result,
            self.issue,
        ]
        size = 4 + len(json.dumps(header, separators=(",", ":")).encode("ascii"))
        if size > MAX_BLOCK_BYTES:
            raise ValueError("block too large")
        for msg in self.messages:
            size += _message_size(msg)
            if size > MAX_BLOCK_BYTES:
                raise ValueError("block too large")
        return size

    def digest(self):
        return _hash(
            "BLOCK",
            self.network,
            str(number(self.height, 1)),
            self.previous,
            [m.transfer.digest() for m in self.messages],
            self.result,
            *(["ISSUE_1_PERCENT"] if self.issue else []),
        )


@dataclass(frozen=True)
class Window:
    checkpoint: Checkpoint
    height: int = 0
    anchor: str = ""
    blocks: tuple[Block, ...] = ()
    view: View = field(init=False, repr=False)
    projected: Checkpoint = field(init=False, repr=False)

    def __post_init__(self):
        number(self.height)
        if self.height == 0:
            genesis = _hash("GENESIS", state_hash(self.checkpoint))
            if self.anchor not in ("", genesis):
                raise ValueError("wrong genesis")
            object.__setattr__(self, "anchor", genesis)
        if not re.fullmatch("[a-f0-9]{96}", self.anchor):
            raise ValueError("invalid anchor")
        if type(self.blocks) is not tuple or len(self.blocks) > LIMIT:
            raise ValueError("invalid window")
        state = self.checkpoint
        previous = self.anchor
        pending = []
        for height, block in enumerate(self.blocks, self.height + 1):
            block.checked_size()
            if (
                number(block.height, 1) != height
                or block.previous != previous
                or block.network != state.network
                or type(block.messages) is not tuple
                or tuple(sorted(block.messages, key=_order)) != block.messages
            ):
                raise ValueError("invalid chain or order")
            state = transition(state, block.messages, height, block.issue)
            if state_hash(state) != block.result:
                raise ValueError("wrong state hash")
            previous = block.digest()
            pending.extend(block.messages)
        # Recheck against consolidated funds only, even across block boundaries.
        object.__setattr__(self, "view", self.checkpoint.propose(*pending))
        object.__setattr__(self, "projected", state)

    @property
    def tip(self):
        return self.blocks[-1].digest() if self.blocks else self.anchor

    def pack(self, messages, issue=False):
        """Select from a compatible, prevalidated queue. Return window and overflow."""
        height = self.height + len(self.blocks) + 1
        header = Block(self.projected.network, height, self.tip, (), "0" * 96, issue)
        space = MAX_BLOCK_BYTES - header.checked_size()
        accounts = {a.instance: a for a in self.projected.accounts}

        def priority(msg):
            op = msg.transfer
            account = accounts[op.source]
            offset = op.nonce - account.nonce - 1
            # Only the first operation can spend accumulated priority.
            score = account.priority(height) if offset == 0 else 0
            return -score, offset, op.digest()

        selected, deferred = [], []
        blocked = set()
        for msg in sorted(messages, key=priority):
            source = msg.transfer.source
            size = _message_size(msg)
            if source in blocked or size > space:
                blocked.add(source)
                deferred.append(msg)
            else:
                blocked.add(source)
                selected.append(msg)
                space -= size
        return self.append(*selected, issue=issue), tuple(deferred)

    def append(self, *messages: Signed, issue=False):
        if len(self.blocks) == LIMIT:
            raise ValueError("window full")
        # Reject oversized candidates before sorting or verifying signatures.
        Block(
            self.projected.network,
            self.height + len(self.blocks) + 1,
            self.tip,
            messages,
            "0" * 96,
            issue,
        ).checked_size()
        ordered = tuple(sorted(messages, key=_order))
        result = transition(
            self.projected, ordered, self.height + len(self.blocks) + 1, issue
        )
        block = Block(
            result.network,
            self.height + len(self.blocks) + 1,
            self.tip,
            ordered,
            state_hash(result),
            issue,
        )
        return self.branch(len(self.blocks), block)

    def branch(self, keep: int, *suffix: Block):
        """Keep a prefix, verify the replacement suffix and release discarded reservations."""
        if number(keep) > len(self.blocks):
            raise ValueError("unknown prefix")
        return replace(self, blocks=self.blocks[:keep] + suffix)

    def advance_local(self, expected_hash: str):
        """Explicit local simulation only. Consensus must authorize this externally."""
        if len(self.blocks) != LIMIT or self.blocks[0].digest() != expected_hash:
            raise ValueError("expected oldest block in a full window")
        updated = transition(
            self.checkpoint,
            self.blocks[0].messages,
            self.height + 1,
            self.blocks[0].issue,
        )
        return Window(updated, self.height + 1, expected_hash, self.blocks[1:])
