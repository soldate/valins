import json
import sqlite3

import pytest
from valins.lab import (
    NAMES,
    CLOCK,
    Session,
    initialize,
    genesis,
    restore,
    encode,
    balances,
)
from valins.consensus import Journal


def test_lab(tmp_path):
    for folder in (*NAMES, "genesis"):
        (tmp_path / folder).mkdir()
    initialize(tmp_path)
    initial = genesis(tmp_path)
    initialize(tmp_path)
    assert initial == genesis(tmp_path)
    db = sqlite3.connect(":memory:")
    session = Session(restore(db, initial))
    with pytest.raises(ValueError):
        session.commit(db)
    for name, a in zip(NAMES, initial.checkpoint.accounts):
        journal = Journal(":memory:")
        key = (tmp_path / name / "secret.key").read_bytes()
        r = session.round
        r.opinion(journal, a.identity.node, key, session.digest, 500)
        msg = r.vote(journal, a.identity.node, key, CLOCK.maturity)
        session.accept(encode(msg))
        journal.close()
        assert session.ready() == (name == "n3")
        if name == "n3":
            break
    end = session.commit(db)
    assert restore(db, initial) == end
    assert balances(end) == dict(n1=9900, n2=10100, n3=10000, n4=10000)
    peer = Session(initial)
    for row in json.loads(db.execute("SELECT votes FROM history").fetchone()[0]):
        peer.accept(row)
        peer.accept(row)
    assert peer.ready()
    with pytest.raises(ValueError):
        Session(end).accept(row)
    db.execute("UPDATE history SET balances='{}'")
    with pytest.raises(ValueError):
        restore(db, initial)
    db.close()
    (tmp_path / "n4" / "secret.key").unlink()
    with pytest.raises(FileNotFoundError):
        initialize(tmp_path)


def test_block_view_is_a_snapshot_before_commit(tmp_path):
    from valins.lab import block_view

    for folder in (*NAMES, "genesis"):
        (tmp_path / folder).mkdir()
    initialize(tmp_path)
    w = genesis(tmp_path)
    s = Session(w)
    registry = {a.identity.node: a.instance for a in w.checkpoint.accounts}
    start = block_view(s, registry, 0)
    assert start["height"] == 1 and start["maturity"] == 6000 and start["tally"] == 7000
    assert start["operations"] == [dict(sender="@joao", receiver="@anap", amount="100")]
    assert start["leader"] == registry[s.round.leader]
    assert not start["votes"] and not start["opinions"]
    for pk, name in registry.items():
        key = (tmp_path / name / "secret.key").read_bytes()
        j = Journal(":memory:")
        s.accept(encode(s.round.opinion(j, pk, key, s.digest, 500)))
        s.accept(encode(s.round.vote(j, pk, key, CLOCK.maturity)))
        j.close()
    final = block_view(s, registry, CLOCK.maturity)
    assert final["support"] == "40000" and final["quorum"] == "20001"
    assert set(final["votes"]) == set(final["opinions"]) == set(NAMES)
    assert start["support"] == "0" and start["votes"] == []
    with pytest.raises(ValueError, match="immature"):
        s.round.advance(w, CLOCK.maturity)
    updated = s.round.advance(w, CLOCK.tally_at)
    assert updated.anchor == final["digest"] and updated.height == final["height"]
