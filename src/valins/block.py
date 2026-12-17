"""Deterministic local blocks and an immutable, bounded provisional branch."""

from dataclasses import dataclass, field, replace
from hashlib import sha384
import json
import re

from .ledger import Checkpoint, Signed, View, number

LIMIT = 6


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
        ]
        for a in sorted(cp.accounts, key=lambda a: a.instance)
    ]
    return _hash("STATE", cp.network, rows)


def _order(message):
    return message.transfer.timestamp_ms, message.transfer.digest()


@dataclass(frozen=True)
class Block:
    network: str
    height: int
    previous: str
    messages: tuple[Signed, ...]
    result: str

    def digest(self):
        return _hash(
            "BLOCK",
            self.network,
            str(number(self.height, 1)),
            self.previous,
            [m.transfer.digest() for m in self.messages],
            self.result,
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
            if (
                number(block.height, 1) != height
                or block.previous != previous
                or block.network != state.network
                or type(block.messages) is not tuple
                or tuple(sorted(block.messages, key=_order)) != block.messages
            ):
                raise ValueError("invalid chain or order")
            state = state.propose(*block.messages).consolidate()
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

    def append(self, *messages: Signed):
        if len(self.blocks) == LIMIT:
            raise ValueError("window full")
        ordered = tuple(sorted(messages, key=_order))
        result = self.projected.propose(*ordered).consolidate()
        block = Block(
            result.network,
            self.height + len(self.blocks) + 1,
            self.tip,
            ordered,
            state_hash(result),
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
        updated = self.checkpoint.propose(*self.blocks[0].messages).consolidate()
        return Window(updated, self.height + 1, expected_hash, self.blocks[1:])
