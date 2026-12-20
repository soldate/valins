"""Run with pytest -s tests/test_capacity.py to inspect logical and wire sizes."""

from contextlib import closing

from valins import lab, mesh, transport
from valins.block import MAX_BLOCK_BYTES, Window
from valins.consensus import Journal
from valins.pipeline import INTERVAL, Pipeline


def test_full_signed_block_and_overflow():
    node, secret = lab.keygen()
    keys = [lab.keygen() for _ in range(601)]
    # Different balances make the expected cut independent of tie-breaking.
    accounts = tuple(
        lab.Account(f"{i:096x}", lab.Identity(f"@user{i}", keys[i][0], node), 10000 + i)
        for i in range(601)
    )
    cp = lab.Checkpoint("lab", accounts)
    initial = Window(cp).append()
    with (
        closing(Journal(":memory:")) as journal,
        closing(Journal(":memory:")) as remote,
    ):
        local = Pipeline(initial, journal.db)
        peer = Pipeline(initial, remote.db)
        for pipe in (local, peer):
            pipe.close(pipe.open(), INTERVAL)
        for i, a in enumerate(accounts[1:], 1):
            op = lab.Transfer(
                "lab", a.instance, accounts[0].instance, 1, 1, 1800000000000 + i, 3
            )
            signed = lab.Signed(op, lab.sign(keys[i][1], op.canonical()))
            mesh.admit(local.db, cp, mesh.encode_request(signed), local.registry, 2)
        election = local.open()
        election.publish(journal, node, secret)
        proof = local.manifest(election)
        first = election.window.blocks[-1]
        count = len(first.messages)
        size = first.checked_size()
        wire = len(mesh.batch_raw([mesh.encode_request(m) for m in first.messages]))
        binary = transport.encode([mesh.encode_request(m) for m in first.messages])
        assert len(binary) <= MAX_BLOCK_BYTES
        print(
            f"{count} payments, {size} logical bytes, {wire} JSON bytes, {len(binary)} binary bytes"
        )
        assert 0 < count < 600
        assert MAX_BLOCK_BYTES - 4096 < size <= MAX_BLOCK_BYTES < wire
        assert {m.transfer.source for m in first.messages} == {
            a.instance for a in accounts[-count:]
        }
        other = peer.open()
        peer.receive(other, proof, download=lambda k: transport.decode(binary))
        assert other.window.tip == election.window.tip
        local.close(election, INTERVAL)
        second = local.open().window.blocks[-1]
        assert {m.transfer.source for m in second.messages} == {
            a.instance for a in accounts[1:-count]
        }
