import pytest
from valins.simulation import Fixture, Scenario, Timing, run


@pytest.fixture(scope="module")
def network():
    return Fixture(30)


def test_paired(network):
    results = [
        run(network, Scenario("base"), Timing(preference=p), 42, 500)
        for p in (3000, 6000)
    ]
    assert results[0] == results[1]
    r = results[0]
    assert r.confirmed == r.active == 5
    assert r.last_ms == Timing().tally_at
    assert r.distinct_votes == 1 and not r.conflicts


@pytest.mark.parametrize(
    "case", [Scenario("split", split=True), Scenario("loss", loss=100)]
)
def test_split_finality(network, case):
    r = run(network, case, Timing(), 10, 0)
    assert (
        not r.conflicts
        and r.confirmed == (2 if case.split else 0)
        and r.distinct_votes == 2
    )


def test_offline(network):
    assert (
        run(network, Scenario("offline", offline=True), Timing(), 0, 0).confirmed == 4
    )
    assert (
        run(Fixture(70), Scenario("offline", 70, True), Timing(), 0, 0).confirmed == 0
    )


def test_seed(network):
    args = (Scenario("loss", loss=20), Timing(), 42, 500)
    assert run(network, *args) == run(Fixture(30), *args)


def test_relay_recovers_lost_messages(network):
    args = (network, Scenario("loss", loss=20), Timing(), 42, 500)
    direct = run(*args)
    relay = run(*args, relay=True)
    assert direct.direct == relay.direct == 40
    assert direct.forwarded == direct.duplicates == 0
    assert direct.confirmed == 3 and direct.distinct_votes == 2 and not direct.conflicts
    assert relay.confirmed == 5 and relay.distinct_votes == 1
    assert not relay.conflicts and relay.duplicates > 0
    assert relay == run(Fixture(30), *args[1:], relay=True)


@pytest.mark.parametrize("delay", [0, 500])
def test_relay_stops_after_first_copy(network, delay):
    result = run(network, Scenario("base"), Timing(), 42, delay, relay=True)
    assert result.confirmed == 5
    assert result.forwarded == result.duplicates
    # Two phases, five origins, four receivers, at most three onward peers.
    assert 0 < result.forwarded <= 2 * 5 * 4 * 3
    assert result.last_ms == Timing().tally_at


def test_relay_respects_partition_and_complete_loss(network):
    split = run(network, Scenario("split", split=True), Timing(), 42, 500, relay=True)
    assert split.forwarded > 0 and split.confirmed == 2 and not split.conflicts
    lost = run(network, Scenario("lost", loss=100), Timing(), 42, 500, relay=True)
    assert lost.forwarded == 0 and lost.confirmed == 0 and not lost.conflicts
