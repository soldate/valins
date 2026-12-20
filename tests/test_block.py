from dataclasses import replace
import pytest
from valins.block import Window, state_hash
from valins.crypto import keygen, sign
from valins.ledger import Account, Checkpoint, Identity, Transfer, Signed

node, _ = keygen()
a, sa = keygen()
b, sb = keygen()
cp = Checkpoint(
    "local",
    (
        Account("a", Identity("@aaaa", a, node), 100),
        Account("b", Identity("@bbbb", b, node), 10),
    ),
)
root = Window(cp)


def pay(amount=20, nonce=1, reverse=False, time=5, until=2):
    source, dest, key = ("b", "a", sb) if reverse else ("a", "b", sa)
    t = Transfer("local", source, dest, amount, nonce, time, until)
    return Signed(t, sign(key, t.canonical()))


@pytest.mark.parametrize("time", [4, 5, 6])
def test_same_block(time):
    x, y = pay(), pay(5, reverse=True, time=time)
    one = root.append(x, y)
    two = Window(replace(cp, accounts=cp.accounts[::-1])).append(
        pay(5, reverse=True, time=time), pay()
    )
    assert one.tip == two.tip
    assert one.blocks[0].result == state_hash(two.projected)
    assert root.branch(0, *two.blocks).tip == one.tip
    with pytest.raises(ValueError):
        root.branch(0, replace(one.blocks[0], messages=one.blocks[0].messages[::-1]))


@pytest.mark.parametrize(
    "change",
    [
        {"previous": "a" * 96},
        {"network": "x"},
        {"height": 2},
        {"result": "0" * 96},
        {"messages": ()},
    ],
)
def test_reject(change):
    block = root.append(pay()).blocks[0]
    with pytest.raises(ValueError):
        root.branch(0, replace(block, **change))


def test_signature_not_part_of_id_but_required():
    msg = pay()
    block = root.append(msg).blocks[0]
    forged = replace(block, messages=(replace(msg, signature=b""),))
    assert forged.digest() == block.digest()
    with pytest.raises(ValueError):
        root.branch(0, forged)


def test_branch():
    base = root.append(pay())
    old = base.append(pay(30, 2)).append()
    alt = base.append(pay(40, 2))
    new = old.branch(1, alt.blocks[1])
    assert old.view.available("a") == 50
    assert new.view.available("a") == 40
    assert new.branch(1).view.available("a") == 80
    assert new.branch(0).view.incoming("b") == 0
    with pytest.raises(ValueError):
        new.branch(2, old.blocks[2])
    for invalid in [pay(), pay(81, 2), pay(11, reverse=True)]:
        with pytest.raises(ValueError):
            base.append(invalid)


def test_slide():
    w = root.append(pay()).append(pay(10, 2))
    first = w.blocks[0].digest()
    with pytest.raises(ValueError):
        w.advance_local(first)
    for _ in range(4):
        w = w.append()
    with pytest.raises(ValueError):
        w.append()
    with pytest.raises(ValueError):
        w.advance_local(w.tip)
    nxt = w.advance_local(first)
    assert nxt.tip == w.tip and nxt.height == 1 and nxt.anchor == first
    assert nxt.checkpoint.supply == 110
    assert nxt.view.available("a") == 70 and nxt.view.incoming("b") == 10
    assert nxt.append(pay(30, reverse=True, until=7)).view.available("b") == 0
    assert nxt.append().blocks[-1].height == 7


def test_empty_destination_can_receive():
    w = root.append(pay(100))
    assert w.projected.resolve("@aaaa").zero_since == 1
    assert w.append(pay(1, reverse=True)).projected.resolve("@aaaa").zero_since is None


def test_size_limit_for_local_and_received_blocks(monkeypatch):
    from valins import block

    msg = pay()
    valid = root.append(msg).blocks[0]
    size = valid.checked_size()
    assert (
        replace(valid, messages=(replace(msg, acceptance=b"abc"),)).checked_size()
        == size + 3
    )
    monkeypatch.setattr(block, "MAX_BLOCK_BYTES", size)
    assert root.append(msg).tip == root.branch(0, valid).tip
    monkeypatch.setattr(block, "MAX_BLOCK_BYTES", size - 1)
    with pytest.raises(ValueError, match="block too large"):
        root.append(msg)
    with pytest.raises(ValueError, match="block too large"):
        root.branch(0, valid)


def test_oversized_batch_rejected_before_signature_checks():
    msg = pay()
    with pytest.raises(ValueError, match="block too large"):
        root.append(*([msg] * 650))


def test_pack_priority_and_nonce_overflow(monkeypatch):
    from valins import block

    assert block.MAX_BLOCK_BYTES == 2097152
    x, y, z = (
        pay(1, until=12),
        pay(1, reverse=True, time=0, until=12),
        pay(1, nonce=2, time=6, until=12),
    )
    start = Window(cp, 10, root.tip)
    size = start.append(x).blocks[0].checked_size()
    monkeypatch.setattr(block, "MAX_BLOCK_BYTES", size)
    first, rest = start.pack([z, y, x])
    assert first.blocks[0].messages == (x,)
    assert rest == (y, z)
    assert first.projected.resolve("@aaaa").priority(11) == 0
    assert first.projected.resolve("@bbbb").priority(11) == 110
    assert first.branch(0).projected == cp
    # A has 99 x 1, B has 110 + 11 after waiting.
    second, rest = first.pack([z, y])
    assert second.blocks[-1].messages == (y,)
    assert rest == (z,)


def test_pack_only_first_operation_spends_priority(monkeypatch):
    from valins import block

    x, y, z = pay(1), pay(1, reverse=True), pay(1, nonce=2, time=6)
    monkeypatch.setattr(
        block, "MAX_BLOCK_BYTES", root.append(x, y).blocks[0].checked_size()
    )
    chosen, rest = root.pack([x, z, y])
    assert chosen.tip == root.append(y, x).tip
    assert rest == (z,)
