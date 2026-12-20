from dataclasses import replace
from contextlib import closing
import pytest
from valins.block import Window
from valins.consensus import OPINION, VOTE, Round, Timing, Journal, Evidence
from valins.crypto import keygen, sign
from valins.ledger import Account, Identity, Checkpoint, Signed, Transfer

a, sa = keygen()
b, sb = keygen()
owner, secret = keygen()
second_owner, third = keygen()[0], keygen()[0]
t = Transfer("test", "x", "y", 1, 1, 0, 2)
payment = Signed(t, sign(secret, t.canonical()))


def setup(balance=5):
    cp = Checkpoint(
        "test",
        (
            Account("x", Identity("@xxxx", owner, a), 3),
            Account("z", Identity("@zzzz", second_owner, a), balance - 3),
            Account("y", Identity("@yyyy", third, b), 10 - balance),
        ),
    )
    w = Window(cp).append(payment)
    for _ in range(5):
        w = w.append()
    r = Round(w)
    other = r.register(Window(cp).append().blocks[0])
    return w, r, w.blocks[0].digest(), other


@pytest.fixture
def j():
    with closing(Journal(":memory:")) as journal:
        yield journal


def test_timing_and_weight(j):
    w, r, x, y = setup(7)
    assert r.leader == a and r.opinion_at(a) == 0
    assert 6000 <= r.opinion_at(b) <= 15000
    with pytest.raises(ValueError):
        r.opinion(j, b, sb, x, r.opinion_at(b) - 1)
    r.opinion(j, b, sb, y, r.opinion_at(b))
    r.opinion(j, a, sa, x, 0)
    with pytest.raises(ValueError):
        r.vote(j, a, sa, 359999)
    assert r.vote(j, b, sb, 360000).block == x
    r.vote(j, a, sa, 360000)
    with pytest.raises(ValueError):
        r.advance(w, 419999)
    updated = r.advance(w, 420000)
    assert Round(updated).weights[a] == 6
    assert r.weights[a] == 7 and not r.evidence
    assert Round(w, Timing(20, 3, 0)).opinion_at(b) == 3


def test_abstentions_and_duplicates(j):
    w, r, x, y = setup(7)
    r.opinion(j, b, sb, x, 15000)
    with pytest.raises(ValueError, match="suspended"):
        r.advance(w, 420000)
    msg = r.vote(j, b, sb, 360000)
    r.receive(msg)
    assert r.tally() == {x: 3}
    assert r.quorum == 6
    assert r.winner() is None
    with pytest.raises(ValueError, match="suspended"):
        r.advance(w, 420000)
    r.vote(j, a, sa, 430000)
    assert r.advance(w, 430000).height == 1


@pytest.mark.parametrize("balance", [5, 6])
def test_partition(j, balance):
    w, r, x, y = setup(balance)
    _, s, _, _ = setup(balance)
    r.opinion(j, a, sa, x, 15000)
    s.opinion(j, b, sb, y, 15000)
    v = r.vote(j, a, sa, 360000)
    u = s.vote(j, b, sb, 360000)
    alt = w.branch(0)
    for _ in range(6):
        alt = alt.append()
    with pytest.raises(ValueError, match="suspended"):
        s.advance(alt, 420000)
    assert r.winner() == (x if balance > 5 else None)
    s.receive(v)
    assert s.winner() == r.winner()
    observer = Round(w)
    observer.register(alt.blocks[0])
    observer.receive(v)
    observer.receive(u)
    assert not observer.evidence
    if balance == 5:
        with pytest.raises(ValueError, match="suspended"):
            observer.advance(w, 420000)
    else:
        assert observer.advance(w, 420000).anchor == x


def test_restart(tmp_path):
    path = tmp_path / "journal.db"
    _, r, x, y = setup(7)
    with closing(Journal(path)) as j:
        r.opinion(j, a, sa, x, 0)
        v = r.vote(j, a, sa, 360000)
    _, s, _, _ = setup(7)
    with closing(Journal(path)) as j:
        with pytest.raises(ValueError):
            s.opinion(j, a, sa, y, 0)
        s.opinion(j, b, sb, y, 15000)
        with pytest.raises(ValueError):
            s.vote(j, a, sa, 360000)
        assert r.vote(j, a, sa, 360000) == v


def test_evidence(j):
    w, r, x, y = setup(7)
    original = r.opinion(j, a, sa, x, 0)
    vote = r.vote(j, a, sa, 360000)
    with closing(Journal(":memory:")) as rogue:
        _, s, _, _ = setup(7)
        alt = s.opinion(rogue, a, sa, y, 0)
        double = s.vote(rogue, a, sa, 360000)
    for msg in (alt, double, double):
        r.receive(msg)
    assert len(r.evidence) == 2
    observer = Round(w)
    for proof in r.evidence.values():
        data = proof.export()
        observer.accept_evidence(Evidence.restore(data))
        with pytest.raises(ValueError):
            Evidence.restore(data.replace(x, y))
    assert set(observer.evidence) == set(r.evidence)
    assert Evidence(double, vote).digest() in r.evidence
    with pytest.raises(ValueError):
        Evidence(original, vote).digest()
    with pytest.raises(ValueError, match="suspended"):
        r.advance(w, 420000)


def test_invalid_messages(j):
    w, r, x, y = setup(7)
    msg = r.opinion(j, a, sa, x, 0)
    for bad in (
        replace(msg, kind=VOTE),
        replace(msg, block=y),
        replace(msg, node=b),
        replace(msg, context=replace(msg.context, height=2)),
    ):
        with pytest.raises(ValueError):
            r.receive(bad)
    assert not r.evidence and not r.weight(VOTE, x)
    with pytest.raises(ValueError):
        r.register(replace(w.blocks[0], result="0" * 96))
    with pytest.raises(ValueError):
        r.opinion(j, b, sa, x, 15000)
    r.opinion(j, b, sb, x, 15000)


def test_tie(j):
    _, r, x, y = setup()
    r.opinion(j, a, sa, x, 15000)
    r.opinion(j, b, sb, y, 15000)
    assert r.preferred() == min(x, y)


def test_odd_supply_and_old_signature(j):
    w, _, _, _ = setup(5)
    accounts = list(w.checkpoint.accounts)
    accounts[0] = replace(accounts[0], balance=4)
    w = Window(Checkpoint("test", tuple(accounts))).append()
    r = Round(w)
    assert r.quorum == 6
    r.opinion(j, a, sa, w.tip, 15000)
    vote = r.vote(j, a, sa, 360000)
    assert r.winner() == w.tip
    old = vote.payload().replace(b'"VALINS","3"', b'"VALINS","2"')
    with pytest.raises(ValueError):
        Round(w).receive(replace(vote, signature=sign(sa, old)))


def test_double_signer_can_still_create_two_majorities(j):
    c, sc = keygen()
    cp = Checkpoint(
        "test",
        tuple(
            Account(
                name,
                Identity("@usr" + name, owner if name == "a" else keygen()[0], key),
                weight,
            )
            for name, key, weight in (("a", a, 49), ("b", b, 49), ("c", c, 2))
        ),
    )
    w = Window(cp).append()
    t2 = Transfer("test", "a", "b", 1, 1, 1, 2)
    alt = Window(cp).append(Signed(t2, sign(secret, t2.canonical())))
    left, right = Round(w), Round(alt)
    left.register(alt.blocks[0])
    right.register(w.blocks[0])
    with closing(Journal(":memory:")) as rogue:
        for r, key, sk, digest, journal in (
            (left, a, sa, w.tip, j),
            (right, b, sb, alt.tip, rogue),
        ):
            r.opinion(j, key, sk, digest, 15000)
            r.vote(j, key, sk, 360000)
            assert r.winner() is None
            double = r.vote(journal, c, sc, 360000)
            assert r.winner() == digest
    left.receive(double)
    assert left.evidence and left.winner() is None
