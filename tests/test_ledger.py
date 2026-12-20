from dataclasses import replace
import sys
import subprocess
import pytest
from valins.crypto import keygen, sign
from valins.ledger import MAX, Account, Identity, Checkpoint, Transfer, Signed

owner, secret = keygen()
node, bank = keygen()
b, other = keygen()
ana = Identity("@anap", owner, node)
bruno = Identity("@bruno", b, node)
cp = Checkpoint("local", (Account("a", ana, 100), Account("b", bruno, 10)))
t = Transfer("local", "a", "b", 20, 1, 100, 2)


def signed(tx=t, key=secret):
    return Signed(tx, sign(key, tx.canonical()))


def test_vector():
    expected = (
        b'["VALINS","1","TRANSFER","local","a",["CREDIT","b"],"20","1","100","2"]'
    )
    digest = "cbfe6f0ffbd99c91897c3039a61607dd5b99c1a9732530a4862a0089cd881cfdfd37812abb35e2c993b6e35ce5fb81bf"
    assert t.canonical() == expected and t.digest() == digest
    code = "from valins.ledger import Transfer;t=Transfer('local','a','b',20,1,100,2);print(t.canonical().decode(),t.digest())"
    assert (
        subprocess.check_output([sys.executable, "-c", code]).strip()
        == expected + b" " + digest.encode()
    )


@pytest.mark.parametrize(
    "change",
    [
        dict(destination="a"),
        dict(amount=1),
        dict(nonce=2),
        dict(network="other"),
        dict(timestamp_ms=101),
    ],
)
def test_tampering(change):
    with pytest.raises(ValueError):
        cp.propose(replace(signed(), transfer=replace(t, **change)))


@pytest.mark.parametrize("amount", [0, -1, 1.001, True, "0.001", MAX + 1, 101])
def test_amount(amount):
    with pytest.raises(ValueError):
        cp.propose(signed(replace(t, amount=amount)))


def test_authority():
    for bad in [
        signed(key=bank),
        signed(key=other),
        signed(replace(t, network="other")),
        signed(replace(t, nonce=2)),
        Signed(t, b""),
    ]:
        with pytest.raises(ValueError):
            cp.propose(bad)
    assert cp.propose().available("a") == 100


def test_reservations():
    first = signed()
    second = signed(replace(t, amount=70, nonce=2))
    view = cp.propose(first, second)
    assert (
        view.available("a") == 10
        and view.available("b") == 10
        and view.incoming("b") == 90
    )
    for msg in [
        first,
        signed(replace(t, nonce=2, amount=81)),
        signed(Transfer("local", "b", "a", 11, 1, 101, 2), other),
    ]:
        with pytest.raises(ValueError):
            cp.propose(first, msg)
    revised = cp.propose(first)
    assert revised.available("a") == 80 and cp.propose().available("a") == 100
    end = revised.consolidate()
    assert end.supply == cp.supply == 110
    assert end.propose().available("b") == 30
    with pytest.raises(ValueError):
        end.propose(first)


def test_reuse():
    stale = signed()
    drained = cp.propose(
        signed(Transfer("local", "b", "a", 10, 1, 101, 2), other)
    ).consolidate()
    from valins.ledger import DAY, expire

    assert drained.resolve("@bruno").expires == 1 + DAY * 365
    drained = expire(drained, 1 + DAY * 365)
    assert len(drained.accounts) == 1
    create = replace(t, destination=bruno)
    with pytest.raises(ValueError):
        drained.propose(signed(create))
    msg = replace(signed(create), acceptance=sign(bank, create.acceptance()))
    with pytest.raises(ValueError):
        cp.propose(msg)
    with pytest.raises(ValueError):
        drained.propose(msg)
    dest = replace(bruno, name="")
    create = replace(t, destination=dest)
    msg = replace(
        signed(create),
        acceptance=sign(other, dest.consent("local")) + sign(bank, create.acceptance()),
    )
    new = drained.propose(msg).consolidate()
    assert new.propose().available(create.digest()) == 20
    assert new.supply == cp.supply
    with pytest.raises(ValueError):
        new.propose(stale)
    with pytest.raises(ValueError):
        new.propose(signed(Transfer("local", "b", "a", 1, 1, 102, 2), other))


def test_overflow():
    with pytest.raises(ValueError):
        Checkpoint("local", (Account("a", ana, MAX), Account("b", bruno, 1)))
