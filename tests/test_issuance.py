from contextlib import closing
from dataclasses import replace
from io import BytesIO
import sqlite3
import pytest

from valins import issuance
from valins.block import Window, transition, ISSUE_DELAY
from valins.consensus import Journal
from valins.lab import NAMES, Session, CLOCK, encode, genesis, initialize, restore
from valins.crypto import keygen, sign
from valins.ledger import Account, Checkpoint, Identity, Policy, Transfer, Signed, MAX

node, _ = keygen()
owner, secret = keygen()
dev = Identity("@dev1", keygen()[0], node)


def account(i, n):
    return Account(i, Identity(f"@usr{i}", owner if i == "b" else keygen()[0], node), n)


cp = Checkpoint(
    "test", (account("a", 1), account("b", 199), Account("c", dev, 100)), Policy(dev)
)


@pytest.mark.parametrize("price", [None, 99, 100])
def test_no_issue(price):
    assert issuance.propose(Window(cp), price) is None


def test_schedule():
    w = issuance.propose(Window(cp), 101)
    assert w.tip != Window(cp).append().tip
    assert w.projected.policy.due == 1441 and not w.checkpoint.policy.due
    with pytest.raises(ValueError):
        w.append(issue=True)
    assert not w.branch(0).projected.policy.due
    with pytest.raises(ValueError):
        Window(cp).branch(0, replace(w.blocks[0], issue=False))
    before = transition(w.projected, (), 1440, False)
    assert before.supply == 300
    result = transition(before, (), 1441, False)
    assert [a.balance for a in result.accounts] == [1, 200, 102]
    assert result.supply == 303 and not result.policy.due
    assert transition(result, (), 1442, False) == result


def test_after_transfers():
    t = Transfer("test", "b", "a", 99, 1, 1, 1441)
    end = transition(
        replace(cp, policy=Policy(dev, 1441)),
        (Signed(t, sign(secret, t.canonical())),),
        1441,
        False,
    )
    assert [a.balance for a in end.accounts] == [101, 101, 101]


def test_residual_without_dev_account():
    initial = Checkpoint("test", (account("a", 99), account("b", 99)), Policy(dev, 1))
    end = transition(initial, (), 1, False)
    assert (
        end.supply == 199
        and next(a for a in end.accounts if a.identity == dev).balance == 1
    )


def test_overflow():
    with pytest.raises(ValueError):
        Window(Checkpoint("test", (account("a", MAX),), Policy(dev))).append(issue=True)


@pytest.mark.parametrize(
    "body,expected",
    [
        (b'{"brl_centavos":101}', 101),
        (b'{"brl_centavos":true}', None),
        (b'{"brl_centavos":null}', None),
        (b"invalid", None),
    ],
)
def test_feed(monkeypatch, body, expected):
    url = "https://example.org/cotacao"
    monkeypatch.setenv("VALINS_QUOTE_URL", url)

    def fetch(source, timeout):
        assert source == url
        f = BytesIO(body)
        f.geturl = lambda: url
        return f

    monkeypatch.setattr(issuance, "urlopen", fetch)
    assert issuance.quote() == expected
    assert issuance.quote("http://example.org") is None


def test_lab_quorum_and_restart(tmp_path):
    for n in (*NAMES, "genesis"):
        (tmp_path / n).mkdir()
    initialize(tmp_path)
    w = genesis(tmp_path, True)
    session = Session(w)
    assert session.choose(100) == session.digest != session.choose(101)
    with closing(sqlite3.connect(":memory:")) as db:
        restore(db, w)
        for i, a in enumerate(w.checkpoint.accounts[:3]):
            sk = (tmp_path / a.instance / "secret.key").read_bytes()
            pk = a.identity.node
            with closing(Journal(":memory:")) as j:
                r = session.round
                session.accept(encode(r.opinion(j, pk, sk, session.choose(101), 500)))
                session.accept(encode(r.vote(j, pk, sk, CLOCK.maturity)))
                assert session.ready() == (i == 2)
                if i < 2:
                    with pytest.raises(ValueError, match="suspended"):
                        session.commit(db)
        end = session.commit(db)
        assert end.checkpoint.policy.due == 1 + ISSUE_DELAY
        assert restore(db, w) == end
        assert len(Session(end).candidates) == 1
