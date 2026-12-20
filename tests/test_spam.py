from dataclasses import replace

import pytest

from valins import crypto, ledger as l, mesh, transport
from valins.block import Window

node, _ = crypto.keygen()
other_node, _ = crypto.keygen()
owner, key = crypto.keygen()
other, other_key = crypto.keygen()
cp = l.Checkpoint(
    "lab",
    (
        l.Account("a", l.Identity("", owner, node), 10000),
        l.Account("b", l.Identity("", other, node), 10000),
    ),
)
ops = (
    l.Transfer("lab", "a", "b", 100, 1, 0, 11),
    l.ChangeRepresentative("lab", "a", other_node, 1, 0, 11),
    l.RegisterName("lab", "a", "@alice", 1, 0, 11),
)


def signed(op, secret=key):
    return l.Signed(op, crypto.sign(secret, op.canonical()))


@pytest.mark.parametrize("op", ops)
def test_signed_window_for_each_operation(op):
    m = signed(op)
    assert (
        mesh.decode_request(
            transport.decode(transport.encode([mesh.encode_request(m)]))[0]
        )
        == m
    )
    for h in [9, 12]:
        with pytest.raises(ValueError, match="alturas"):
            Window(cp, h - 1, "0" * 96).append(m)
    for h in [10, 11]:
        projected = Window(cp, h - 1, "0" * 96).append(m).projected
        assert projected.accounts[0].priority(h) == 0
    with pytest.raises(ValueError):
        cp.propose(replace(m, transfer=replace(op, valid_until=12)))
    with pytest.raises(ValueError):
        cp.propose(signed(replace(op, valid_until=True)))


@pytest.mark.parametrize("first,second", [(a, b) for a in ops for b in ops if a != b])
def test_shared_block_limit(first, second):
    x, y = signed(first), signed(replace(second, nonce=2, timestamp_ms=1))
    w = Window(cp, 9, "0" * 96)
    with pytest.raises(ValueError, match="one outgoing"):
        w.append(x, y)
    assert w.append(x).append(y).projected.accounts[0].nonce == 2


def test_weighted_priority_does_not_age_new_funds():
    h = 10 * l.DAY
    payment = replace(ops[0], amount=10000, valid_until=h)
    a, b = cp.propose(signed(payment)).consolidate(h).accounts
    assert b.balance == 20000 and b.priority(h) == 10000 * h
    assert b.priority(h + 1) == 10000 * h + 20000
    assert a.priority(h) == 0
    assert mesh.rank(b, h, "id") == (-10000 * h, "id")
    assert b.priority(100 * l.DAY) == b.balance * 30 * l.DAY
    with pytest.raises(ValueError):
        cp.propose(signed(replace(payment, destination="a")))


def test_dust_does_not_reset_age_or_inherit_excess():
    h = 60 * l.DAY
    msg = signed(replace(ops[0], amount=1, valid_until=h))
    a, b = cp.propose(msg).consolidate(h).accounts
    assert b.priority(h) == 10000 * 30 * l.DAY
    assert a.priority(h) == 0
    reply = signed(l.Transfer("lab", "b", "a", 1, 1, 2, h + 1), other_key)
    after = l.Checkpoint("lab", (a, b)).propose(reply).consolidate(h + 1)
    assert after.accounts[0].priority(h + 1) == 9999
    assert after.accounts[1].priority(h + 1) == 0
