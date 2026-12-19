from contextlib import closing
import pytest
from valins import lab, mesh
from valins.consensus import Journal
from valins.pipeline import Pipeline, INTERVAL


@pytest.fixture
def network(tmp_path):
    for name in (*lab.NAMES, "genesis"):
        (tmp_path / name).mkdir()
    lab.initialize(tmp_path)
    with closing(Journal(tmp_path / "lab.sqlite")) as journal:

        def restore():
            return Pipeline(lab.genesis(tmp_path), journal.db)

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
            status.pop("mesh")
            assert lab.schedule(tmp_path, "@joao", "@anap", status, "2") == 7
        if slot == 6:
            record = mesh.encode_request(lab.decode(tmp_path / "requests" / "7"))
            mesh.admit(pipe.db, pipe.window.checkpoint, record, pipe.registry)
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


def payment(root, source, destination, amount, nonce):
    op = lab.Transfer("lab", source, destination, amount, nonce, 123)
    signature = lab.sign((root / "wallet" / source).read_bytes(), op.canonical())
    return mesh.encode_request(lab.Signed(op, signature))


def test_independent_queues_converge_and_recover(tmp_path):
    for folder in (*lab.NAMES, "genesis"):
        (tmp_path / folder).mkdir()
    lab.initialize(tmp_path)
    first = payment(tmp_path, "n1", "n3", 200, 2)
    second = payment(tmp_path, "n2", "n4", 150, 1)
    initial = lab.genesis(tmp_path)
    journals = [Journal(tmp_path / n / "test.sqlite") for n in lab.NAMES]
    pipes = [Pipeline(initial, j.db) for j in journals]
    try:
        for slot in range(1, 11):
            if slot == 5:
                for p, request in zip(pipes, [first, second]):
                    mesh.admit(p.db, p.window.checkpoint, request, p.registry)
                assert not mesh.pending(pipes[2].db)
            elections = [p.open() for p in pipes]
            for n, p, e, j in zip(lab.NAMES, pipes, elections, journals):
                e.publish(j, p.keys[n], (tmp_path / n / "secret.key").read_bytes())
            if slot == 5:
                assert len({e.window.tip for e in elections}) == 3
                assert pipes[0].open().window.tip == elections[0].proposal.tip
            proofs = [p.proof(e) for p, e in zip(pipes, elections)]
            for i, (p, e) in enumerate(zip(pipes, elections)):
                for proof in proofs[i:] + proofs[:i]:
                    p.receive(e, proof)
                if slot == 5:
                    assert e.supports == [40000, 40000, 40000, 20000]
                    assert not e.window.blocks[-1].messages
                    assert len(mesh.pending(p.db)) == 2
                p.close(e, INTERVAL)
            assert len({p.window.tip for p in pipes}) == 1
        for p in pipes:
            assert not mesh.pending(p.db)
            assert p.window.checkpoint.resolve("@leon").balance == 10150
            assert p.window.checkpoint.resolve("@bianca").balance == 10200
            assert Pipeline(initial, p.db).window == p.window
    finally:
        for j in journals:
            j.close()


def test_invalid_requests_and_substituted_proposals(network, tmp_path):
    pipe, _, vote = network
    election = pipe.open()
    vote(election, "n1")
    pipe.close(election, INTERVAL)
    election = pipe.open()
    vote(election, "n1")
    record = payment(tmp_path, "n3", "n2", 10, 1)
    with pytest.raises(ValueError):
        mesh.admit(pipe.db, pipe.window.checkpoint, record[:-1] + ["00"], pipe.registry)
    assert not mesh.pending(pipe.db)
    forged = pipe.proof(election)
    forged["n1"][1][-1] = record
    with pytest.raises(ValueError):
        pipe.receive(election, forged)
    assert election.support == 10000


def test_conflicting_authenticated_tips_are_recorded_once(network, tmp_path):
    from valins.consensus import Evidence
    from valins.pipeline import path_of

    pipe, _, vote = network
    first = pipe.open()
    vote(first, "n1")
    pipe.close(first, INTERVAL)
    current = pipe.open()
    vote(current, "n1")
    alternate = pipe.window.append(
        mesh.decode_request(payment(tmp_path, "n3", "n2", 1, 1))
    )
    key = pipe.keys["n1"]
    sig = lab.sign(
        (tmp_path / "n1" / "secret.key").read_bytes(),
        current.ballot(key, alternate).payload(),
    )
    for _ in range(2):
        pipe.receive(current, {"n1": [sig.hex(), path_of(alternate)]})
    assert current.support == 10000
    [(proof,)] = pipe.db.execute("SELECT evidence FROM conflicts")
    assert Evidence.restore(proof).first.node == key
