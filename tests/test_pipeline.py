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
            mesh.admit(pipe.db, pipe.window.checkpoint, record, pipe.registry, 7)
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


def payment(root, source, destination, amount, nonce, until=3):
    op = lab.Transfer("lab", source, destination, amount, nonce, 123, until)
    signature = lab.sign((root / "wallet" / source).read_bytes(), op.canonical())
    return mesh.encode_request(lab.Signed(op, signature))


def test_independent_queues_converge_and_recover(tmp_path):
    for folder in (*lab.NAMES, "genesis"):
        (tmp_path / folder).mkdir()
    lab.initialize(tmp_path)
    first = payment(tmp_path, "n1", "n3", 200, 2, 6)
    second = payment(tmp_path, "n2", "n4", 150, 1, 6)
    initial = lab.genesis(tmp_path)
    journals = [Journal(tmp_path / n / "test.sqlite") for n in lab.NAMES]
    pipes = [Pipeline(initial, j.db) for j in journals]
    try:
        for slot in range(1, 11):
            if slot == 5:
                for p, request in zip(pipes, [first, second]):
                    mesh.admit(p.db, p.window.checkpoint, request, p.registry, 5)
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
        mesh.admit(
            pipe.db, pipe.window.checkpoint, record[:-1] + ["00"], pipe.registry, 2
        )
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


def test_spam_and_queue_replacement(network, tmp_path, monkeypatch):
    pipe, _, vote = network
    for _ in range(4):
        election = pipe.open()
        for name in lab.NAMES:
            vote(election, name)
        pipe.close(election, INTERVAL)
    # n1 sent at height 1. n2 now has more funds and a longer idle period.
    cp = pipe.window.checkpoint
    monkeypatch.setattr(mesh, "MAX_PENDING", 2)

    def admit(record):
        return mesh.admit(pipe.db, cp, record, pipe.registry, 5)

    x = payment(tmp_path, "n1", "n2", 1, 2, 6)
    y = payment(tmp_path, "n3", "n1", 1, 1, 6)
    z = payment(tmp_path, "n2", "n4", 1, 1, 6)
    for _ in range(100):
        admit(x)
    for amount in range(2, 10):
        with pytest.raises(ValueError, match="source already"):
            admit(payment(tmp_path, "n1", "n3", amount, 2, 6))
    assert mesh.pending(pipe.db) == [x]
    admit(y)
    admit(z)
    with pytest.raises(ValueError, match="queue full"):
        admit(x)
    assert sorted(mesh.pending(pipe.db)) == sorted([y, z])
    assert len(pipe.open().window.blocks[-1].messages) == 2


def test_batch_priority_and_overflow(network, tmp_path, monkeypatch):
    from valins import block

    pipe, _, vote = network
    first = pipe.open()
    vote(first, "n1")
    pipe.close(first, INTERVAL)
    # Simulate a crowded block by making exactly one simple payment fit.
    x = payment(tmp_path, "n3", "n4", 2, 1)
    y = payment(tmp_path, "n2", "n4", 2, 1)
    for r in (x, y):
        mesh.admit(pipe.db, pipe.window.checkpoint, r, pipe.registry, 2)
    size = pipe.window.append(mesh.decode_request(x)).blocks[-1].checked_size()
    monkeypatch.setattr(block, "MAX_BLOCK_BYTES", size)
    e = pipe.open()
    assert e.window.blocks[-1].messages == (mesh.decode_request(y),)
    vote(e, "n1")
    pipe.close(e, INTERVAL)
    assert pipe.open().window.blocks[-1].messages == (mesh.decode_request(x),)


def test_competing_openings_and_batch_download(network, tmp_path):
    from valins.pipeline import path_of

    pipe, _, vote = network
    first = pipe.open()
    vote(first, "n1")
    pipe.close(first, INTERVAL)
    owner, secret = lab.keygen()
    for source in ("n3", "n4"):
        dest = lab.Identity("", owner, pipe.keys["n1"])
        op = lab.Transfer("lab", source, dest, 10, 1, 101, 3)
        msg = lab.Signed(
            op,
            lab.sign((tmp_path / "wallet" / source).read_bytes(), op.canonical()),
            lab.sign(secret, dest.consent("lab"))
            + lab.sign((tmp_path / "n1" / "secret.key").read_bytes(), op.acceptance()),
        )
        mesh.admit(
            pipe.db, pipe.window.checkpoint, mesh.encode_request(msg), pipe.registry, 2
        )
    mesh.admit(
        pipe.db,
        pipe.window.checkpoint,
        payment(tmp_path, "n2", "n4", 10, 1),
        pipe.registry,
        2,
    )
    election = pipe.open()
    assert len(election.window.blocks[-1].messages) == 2
    vote(election, "n1")
    manifest = pipe.manifest(election)
    key = manifest["n1"][1][-1]
    assert mesh.load_batch(pipe.db, key) == path_of(election.window)[-1]
    with closing(Journal(":memory:")) as j:
        peer = Pipeline(lab.genesis(tmp_path), j.db)
        peer.close(peer.open(), INTERVAL)
        rival = peer.open()
        with pytest.raises(ValueError, match="wrong batch hash"):
            peer.receive(rival, manifest, download=lambda _: [])
        assert rival.support == 0
        peer.receive(rival, manifest, download=lambda k: mesh.load_batch(pipe.db, k))
        assert rival.window.tip == election.window.tip
        assert peer.manifest(rival) == manifest
        assert len(mesh.pending(peer.db)) == 2  # The initial payment ended at height 2.


def test_expiry_does_not_cancel_last_slot_or_replay(network, tmp_path):
    pipe, restore, vote = network
    first = pipe.open()
    vote(first, "n1")
    pipe.close(first, INTERVAL)
    record = payment(tmp_path, "n3", "n2", 1, 1, 2)
    mesh.admit(pipe.db, pipe.window.checkpoint, record, pipe.registry, 2)
    for slot in range(2, 6):
        election = pipe.open()
        for name in lab.NAMES:
            vote(election, name)
        status = lab.live_status(
            pipe, election, "n1", dict.fromkeys(lab.NAMES, 0), 0, None
        )
        assert status["in_flight"]["n3"]["height"] == 2
        pipe.close(election, INTERVAL)
        assert not mesh.pending(pipe.db)
        with pytest.raises(ValueError, match="alturas"):
            mesh.admit(pipe.db, pipe.window.checkpoint, record, pipe.registry, slot + 1)
    assert pipe.window.checkpoint.resolve("@bianca").balance == 9999
    assert restore().window == pipe.window


def test_expired_queue_entry_without_inclusion(network, tmp_path, monkeypatch):
    from valins import block

    pipe, _, vote = network
    e = pipe.open()
    vote(e, "n1")
    pipe.close(e, INTERVAL)
    row = payment(tmp_path, "n3", "n2", 1, 1, 3)
    mesh.admit(pipe.db, pipe.window.checkpoint, row, pipe.registry, 2)
    # Simulate two consecutive proposals with no space left.
    for slot in [2, 3]:
        with monkeypatch.context() as patch:
            patch.setattr(
                block.Window, "pack", lambda w, messages: (w.append(), tuple(messages))
            )
            e = pipe.open()
        vote(e, "n1")
        pipe.close(e, INTERVAL)
        assert bool(mesh.pending(pipe.db)) == (slot == 2)
    assert pipe.window.projected.resolve("@bianca").nonce == 0
    fresh = payment(tmp_path, "n3", "n2", 1, 1, 5)
    mesh.admit(pipe.db, pipe.window.checkpoint, fresh, pipe.registry, 4)
