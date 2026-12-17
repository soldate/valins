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
    for name, a in zip(NAMES, initial.checkpoint.accounts):
        journal = Journal(":memory:")
        key = (tmp_path / name / "secret.key").read_bytes()
        r = session.round
        r.opinion(journal, a.identity.node, key, session.digest, 500)
        msg = r.vote(journal, a.identity.node, key, CLOCK.maturity)
        session.accept(encode(msg))
        journal.close()
        if name == "n2":
            assert not session.ready()
            with pytest.raises(ValueError):
                session.commit(db)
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
