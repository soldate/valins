from contextlib import closing
import pytest
from valins import lab
from valins.consensus import Journal
from valins.pipeline import Pipeline, INTERVAL


@pytest.fixture
def network(tmp_path):
    for name in (*lab.NAMES, "genesis"):
        (tmp_path / name).mkdir()
    lab.initialize(tmp_path)
    with closing(Journal(tmp_path / "lab.sqlite")) as journal:

        def restore():
            return Pipeline(lab.genesis(tmp_path), tmp_path / "requests", journal.db)

        pipe = restore()

        def vote(election, name):
            election.publish(
                journal, pipe.keys[name], (tmp_path / name / "secret.key").read_bytes()
            )

        yield pipe, restore, vote


def test_overlapping_quorum_and_restart(network):
    pipe, restore, vote = network
    for slot in range(1, 4):
        election = pipe.open()
        assert election.slot == slot
        vote(election, "n1")
        old = pipe.proof(election)
        pipe.close(election, INTERVAL)
        assert pipe.window.height == 0
    election = pipe.open()
    with pytest.raises(ValueError):
        pipe.receive(election, old)
    vote(election, "n1")
    vote(election, "n2")
    pipe.receive(election, pipe.proof(election))
    assert election.support == 20000
    with pytest.raises(ValueError, match="suspended"):
        pipe.close(election, INTERVAL)
    resumed = restore().open()
    vote(resumed, "n1")
    assert resumed.records[pipe.keys["n1"]] == election.records[pipe.keys["n1"]]
    vote(election, "n3")
    with pytest.raises(ValueError, match="still open"):
        pipe.close(election, INTERVAL - 1)
    pipe.close(election, INTERVAL)
    assert pipe.window.height == 1
    assert [b.height for b in pipe.window.blocks] == [2, 3, 4]
    assert restore().window == pipe.window
    next_turn = pipe.open()
    assert next_turn.weights[pipe.keys["n2"]] == 10100
    assert next_turn.slot == 5
    pipe.db.execute("UPDATE tips SET proof='{}' WHERE slot=4")
    with pytest.raises(ValueError, match="suspended"):
        restore()


def test_payment_enters_only_at_fourth_turn(network, tmp_path):
    pipe, restore, vote = network
    for slot in range(1, 11):
        election = pipe.open()
        for name in ("n1", "n2", "n3"):
            vote(election, name)
        status = lab.live_status(
            pipe, election, "n1", dict.fromkeys(lab.NAMES, 0), 0, None
        )
        assert [b["turn"] for b in status["blocks"]] == list(range(min(slot, 4), 0, -1))
        if slot == 5:
            assert lab.schedule(tmp_path, "@joao", "@anap", status, "2") == 7
        if slot >= 7:
            assert status["balances"]["@joao"] == 9900
            assert (
                next(b for b in status["blocks"] if b["height"] == 7)["operations"][0][
                    "amount"
                ]
                == "200"
            )
        pipe.close(election, INTERVAL)
    assert pipe.window.checkpoint.resolve("@joao").balance == 9700
    assert restore().window == pipe.window
    assert lab.ledger_at(tmp_path, 7) == pipe.window.checkpoint
