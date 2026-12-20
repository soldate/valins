from dataclasses import replace
import pytest
from valins import crypto, ledger as l, mesh, transport
from valins.block import Window, state_hash
from valins.pipeline import INTERVAL


def signed(op, key, proof=b""):
    return l.Signed(op, crypto.sign(key, op.canonical()), proof)


@pytest.fixture
def fixture():
    node, bank = crypto.keygen()
    a, sa = crypto.keygen()
    b, sb = crypto.keygen()
    cp = l.Checkpoint(
        "lab",
        (
            l.Account("a", l.Identity("", a, node), 100),
            l.Account("b", l.Identity("", b, node), 200),
        ),
    )
    return cp, sa, sb, bank


def test_name_competition_and_wire(fixture):
    cp, sa, sb, _ = fixture
    x = l.RegisterName("lab", "a", "@teste", 1, 50, 20)
    first = signed(x, sa)
    rival = signed(replace(x, source="b"), sb)
    for bad in [
        signed(x, sb),
        replace(first, transfer=replace(x, name="@outra")),
        replace(first, acceptance=b"x"),
    ]:
        with pytest.raises(ValueError):
            cp.propose(bad)
    for pair in [(first, rival), (rival, first)]:
        with pytest.raises(ValueError):
            cp.propose(*pair)
    rows = transport.decode(transport.encode([mesh.encode_request(first)]))
    assert mesh.decode_request(rows[0]) == first
    view = cp.propose(first)
    assert view.available("a") == 0 and cp.supply == 300
    with pytest.raises(ValueError):
        cp.propose(first, signed(l.Transfer("lab", "a", "b", 1, 2, 51, 2), sa))
    end = view.consolidate(20)
    assert end.supply == 200 and end.resolve("@teste").balance == 0
    assert end.resolve(cp.accounts[0].identity.address).instance == "a"
    for bad in [first, rival, signed(replace(x, name="@outro", nonce=2), sa)]:
        with pytest.raises(ValueError):
            end.propose(bad)
    assert end.resolve("@teste").expires == 20 + 365 * l.DAY
    expired = l.expire(end, 20 + 365 * l.DAY)
    assert (
        expired.propose(
            signed(replace(rival.transfer, valid_until=21 + 365 * l.DAY), sb)
        )
        .consolidate(21 + 365 * l.DAY)
        .resolve("@teste")
        .instance
        == "b"
    )


def test_expiration_and_revival(fixture):
    cp, sa, sb, _ = fixture
    assert l.DAY * INTERVAL == 86400000
    msg = signed(l.Transfer("lab", "a", "b", 100, 1, 1, 6), sa)
    empty = cp.propose(msg).consolidate(5)
    assert empty.accounts[0].expires == 5 + l.DAY
    assert state_hash(empty) != state_hash(cp.propose(msg).consolidate(6))
    assert l.expire(empty, 4 + l.DAY) == empty
    topup = signed(l.Transfer("lab", "b", "a", 1, 1, 2, 5 + l.DAY), sb)
    assert empty.propose(topup).consolidate(5 + l.DAY).accounts[0].expires is None
    with pytest.raises(ValueError):
        l.expire(empty, 5 + l.DAY).propose(topup)
    with pytest.raises(ValueError):
        empty.propose(signed(l.RegisterName("lab", "a", "@abcd", 2, 2, 2), sa))


def test_receiver_consent(fixture):
    cp, sa, _, bank = fixture
    pk, sk = crypto.keygen()
    dest = l.Identity("", pk, cp.accounts[0].identity.node)
    op = l.Transfer("lab", "a", dest, 1, 1, 1, 2)
    node_sig = crypto.sign(bank, op.acceptance())
    for proof in [
        b"",
        crypto.sign(sa, dest.consent("lab")),
        crypto.sign(sk, dest.consent("other")),
        crypto.sign(sk, replace(dest, node=crypto.keygen()[0]).consent("lab")),
    ]:
        with pytest.raises(ValueError):
            cp.propose(signed(op, sa, proof + node_sig))
    msg = signed(op, sa, crypto.sign(sk, dest.consent("lab")) + node_sig)
    end = Window(cp).append(msg).projected
    assert end.resolve(dest.address).balance == 1
    assert end.resolve(dest.address).identity.name == ""
