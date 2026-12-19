from dataclasses import replace
import pytest

from valins.block import Window, LIMIT
from valins.consensus import Round
from valins.crypto import keygen, sign
from valins.lab import activity, initialize, genesis, requested, schedule, NAMES
from valins.ledger import (
    Identity,
    Account,
    Checkpoint,
    Transfer,
    ChangeRepresentative,
    Signed,
)

owner, secret = keygen()
old, old_secret = keygen()
new, new_secret = keygen()
joao = Account("id", Identity("@joao", owner, old), 500)
ana = Account("other", Identity("@anap", keygen()[0], new), 200)
cp = Checkpoint("test", (joao, ana))
change = ChangeRepresentative("test", "id", new, 1, 100)


def signed(op, key=secret):
    return Signed(op, sign(key, op.canonical()))


@pytest.mark.parametrize(
    "name",
    [
        "joao",
        "joao@bank",
        "@",
        "@@john",
        "@Joao",
        "@a b",
        "@ana",
        "@1abc",
        "@ab_c",
        "@ab.c",
        "@ab-c",
        "@ação",
        "@abcdefghijklm",
    ],
)
def test_name(name):
    with pytest.raises(ValueError):
        replace(joao.identity, name=name)


def test_global_uniqueness():
    with pytest.raises(ValueError):
        Checkpoint(
            "test", (joao, replace(ana, identity=replace(ana.identity, name="@joao")))
        )
    with pytest.raises(ValueError):
        cp.resolve("@missing")


@pytest.mark.parametrize("key", [old_secret, new_secret])
def test_only_owner(key):
    with pytest.raises(ValueError):
        cp.propose(signed(change, key))


def test_signed_context():
    for op in [
        replace(change, node=keygen()[0]),
        replace(change, source="other"),
        replace(change, network="another"),
        replace(change, nonce=2),
        replace(change, timestamp_ms=1),
    ]:
        with pytest.raises(ValueError):
            cp.propose(replace(signed(change), transfer=op))
    for bad in (owner, old, b"short"):
        with pytest.raises(ValueError):
            cp.propose(signed(replace(change, node=bad)))
    with pytest.raises(ValueError):
        cp.propose(replace(signed(change), acceptance=b"extra"))


def test_change_and_payment():
    msg = signed(change)
    pending = Window(cp).append(msg)
    assert Round(pending).weights == {old: 500, new: 200}
    assert pending.branch(0).projected == cp
    assert pending.view.available("id") == 500 and pending.view.incoming("id") == 0
    for _ in range(LIMIT - 1):
        pending = pending.append()
    end = pending.advance_local(pending.blocks[0].digest())
    assert end.checkpoint.resolve("@joao") == replace(
        joao, identity=replace(joao.identity, node=new), nonce=1, last_activity=1
    )
    assert Round(end).weights == {new: 700}
    with pytest.raises(ValueError):
        end.append(msg)
    pay = Transfer("test", "id", "other", 100, 2, 101)
    with pytest.raises(ValueError):
        end.append(signed(pay, new_secret))
    assert end.append(signed(pay)).projected.resolve("@joao").balance == 400
    together = Window(cp).append(signed(pay), msg).projected
    later = end.append(signed(pay)).projected
    assert later.resolve("@joao").last_activity == 7
    assert together.resolve("@joao").last_activity == 1
    assert together.accounts == tuple(
        replace(a, last_activity=1) if a.instance == "id" else a for a in later.accounts
    )
    with pytest.raises(ValueError):
        cp.propose(msg, signed(replace(pay, nonce=1)))


def test_lab_change_when_inactive(tmp_path):
    for name in (*NAMES, "genesis"):
        (tmp_path / name).mkdir()
    initialize(tmp_path)
    w = genesis(tmp_path)
    w = w.advance_local(w.blocks[0].digest()).append()
    registry = {a.identity.node: a.instance for a in w.checkpoint.accounts}
    last = dict.fromkeys(NAMES, 15)
    last["n1"] = 0
    status = activity(w.checkpoint, registry, last, 15)
    assert list(status["alerts"]) == ["@joao"]
    assert status["representatives"]["@joao"] == "n1"
    status["height"] = 1
    assert schedule(tmp_path, "@joao", "n2", status) == 3
    with pytest.raises(FileExistsError):
        schedule(tmp_path, "@joao", "n3", dict(status, height=2))
    w = w.advance_local(w.blocks[0].digest()).append()
    w = requested(w, tmp_path / "requests")
    assert (
        w.projected.resolve("@joao").identity.node
        == w.checkpoint.resolve("@anap").identity.node
    )
    assert not activity(w.projected, registry, last, 15)["alerts"]


@pytest.mark.parametrize("value", ["0", "-1", "1.234", "1e2", "1,", "0,00", "99,01"])
def test_invalid_payment(tmp_path, value):
    _, status = payment_setup(tmp_path)
    with pytest.raises(ValueError):
        schedule(tmp_path, "@joao", "@anap", status, value)
    assert not list((tmp_path / "requests").iterdir())


def payment_setup(root):
    for name in (*NAMES, "genesis"):
        (root / name).mkdir()
    initialize(root)
    w = genesis(root)
    w = w.advance_local(w.blocks[0].digest()).append()
    cp = w.checkpoint
    status = activity(
        cp,
        {a.identity.node: a.instance for a in cp.accounts},
        dict.fromkeys(NAMES, 0),
        0,
    )
    status.update(height=1, balances={a.identity.name: a.balance for a in cp.accounts})
    return w, status


@pytest.mark.parametrize("value,amount", [("12,50", 1250), ("0.01", 1), ("99", 9900)])
def test_wallet_payment(tmp_path, value, amount):
    w, status = payment_setup(tmp_path)
    for dest in ("@joao", "@unknown"):
        with pytest.raises(ValueError):
            schedule(tmp_path, "@joao", dest, status, value)
    assert schedule(tmp_path, "@joao", "@bianca", status, value) == 3
    with pytest.raises(FileExistsError):
        schedule(tmp_path, "@joao", "n3", status)
    w = w.advance_local(w.blocks[0].digest()).append()
    w = requested(w, tmp_path / "requests")
    cp = w.advance_local(w.blocks[0].digest()).checkpoint
    assert cp.supply == 40000
    assert cp.resolve("@bianca").balance == 10000 + amount
    assert {a.identity.name: a.balance for a in cp.accounts}.get(
        "@joao", 0
    ) == 9900 - amount


@pytest.mark.parametrize("name", ["@a123", "@abcdefghijkl"])
def test_valid_name_boundaries(name):
    assert replace(joao.identity, name=name).name == name
