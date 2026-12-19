import pytest

from valins.elections import Case, preferred, run


def test_heaviest_parent_before_child():
    tips = {0: (0, 1), 1: (0, 2), 2: (1, 1)}
    assert preferred((), tips, (30, 25, 45)) == (0, 1)
    assert preferred((1,), tips, (30, 25, 45)) == (1, 1)


def test_six_turn_pipeline():
    result = run(Case("normal"), 42)
    assert result.first_support == (55, 100, 100, 100, 100, 100)
    assert result.deadlines == ((90000, 5), (105000, 5), (120000, 5))
    assert result.first_majority


def test_partition():
    split = run(Case("split", split_turns=8), 42)
    assert split.deadlines == ((90000, 2),) and split.first_majority
    tied = run(Case("tie", weights=(25, 25, 20, 15, 15), split_turns=8), 42)
    assert tied.deadlines == ((90000, 0),) and not tied.first_majority
    assert run(Case("rejoin", split_turns=3), 42).deadlines[-1] == (120000, 5)


def test_missing_definitive_votes_and_offline_weight():
    no_delivery = run(Case("loss", loss=100), 42)
    assert no_delivery.first_majority and no_delivery.deadlines == ((90000, 0),)
    offline = run(Case("offline", weights=(70, 25, 20, 15, 10), offline=(0,)), 42)
    assert not offline.first_majority and offline.deadlines == ((90000, 0),)


@pytest.mark.parametrize("turns", [3, 4, 6])
def test_reproducible_late_votes(turns):
    case = Case("late", loss=20)
    for seed in range(20):
        result = run(case, seed, turns, 60000 // turns, 18000)
        assert result.deadlines[0][0] == 60000
        assert result == run(case, seed, turns, 60000 // turns, 18000)


@pytest.mark.parametrize("relay", [False, True])
def test_minority_recovers_without_forcing_majority_to_wait(relay):
    case = Case("split", split_turns=6)
    result = run(case, 42, extra=4, relay=relay)
    assert result.deadlines == ((90000, 2), (105000, 5), (120000, 5))
    assert result.confirmed_at[:2] == ((90000, 105000, 120000),) * 2
    assert result.confirmed_at[2:] == ((105000, 105000, 120000),) * 3
    assert result.repairs > 0
    assert result.completed(3) and not result.on_time(3)


def test_recovery_cannot_create_a_majority_or_bypass_partition():
    tied = run(
        Case("tie", weights=(25, 25, 20, 15, 15), split_turns=6),
        42,
        extra=4,
        relay=True,
    )
    assert not tied.first_majority and not any(tied.confirmed_at)
    split = run(Case("permanent", split_turns=12), 42, extra=4, relay=True)
    assert split.first_majority and split.confirmed_at[2:] == ((), (), ())
    lost = run(Case("lost", loss=100), 42, extra=4, relay=True)
    assert lost.first_majority and not any(lost.confirmed_at)
    assert lost.forwarded == 0 and lost.repairs > 0


def test_relay_cost_and_deduplication():
    base = run(Case("normal"), 42, extra=4)
    relay = run(Case("normal"), 42, extra=4, relay=True)
    assert base.on_time(3) and relay.on_time(3)
    assert base.direct == relay.direct == 160
    assert base.repairs == relay.repairs == base.forwarded == 0
    assert 0 < relay.forwarded <= 3 * relay.direct
    loss = Case("loss", loss=20)
    assert run(loss, 42, extra=4, relay=True).on_time(3)
    reduced = run(loss, 42, extra=4)
    assert not reduced.on_time(3) and reduced.completed(3)
    assert reduced == run(loss, 42, extra=4)


def test_old_votes_do_not_replace_a_newer_tip_or_count_twice():
    from valins.elections import Network

    net = Network(Case("base"), 42, 10000, 0, True)
    net.publish(0, 0, (0, 0))
    net.publish(1, 0, (0,))
    net.deliver(2)
    assert net.latest(3, 1) == {0: (0,)}
    assert net.latest(3, 2) == {0: (0, 0)}
    assert net.winner(3, (), 1, 51) is None
    net.publish(3, 1, (0, 1))
    net.deliver(4)
    assert net.winner(3, (), 1, 51) is None
    assert net.winner(3, (), 2, 51) == (0,)
    assert net.winner(3, (1,), 2, 51) is None


def test_recovery_limits_and_deadlines():
    with pytest.raises(ValueError):
        run(Case("bad"), 42, extra=-1)
    for seed in range(15):
        case = Case("late", loss=20)
        r = run(case, seed, relay=True, extra=4, delay=15000)
        for row in r.confirmed_at:
            assert list(row) == sorted(row)
            assert all((6 + i) * 15000 <= t <= 180000 for i, t in enumerate(row))


def test_final_relay_only_saves_traffic_during_warmup():
    baseline = run(Case("normal"), 42, blocks=30, delay=0)
    all_votes = run(Case("normal"), 42, blocks=30, delay=0, relay=True)
    finals = run(Case("normal"), 42, blocks=30, delay=0, relay_final=True)
    assert baseline.deadlines == all_votes.deadlines == finals.deadlines
    # With zero latency the same duplicate suppression occurs on every turn.
    assert 0 < finals.forwarded < all_votes.forwarded
    assert all_votes.forwarded * 30 == finals.forwarded * 35


def test_fixed_wall_time_cut_and_deadline():
    case = Case("split", weights=(25, 25, 20, 15, 15), split_ms=30000)
    fast = run(
        case, 42, turns=4, interval=10000, delay=0, blocks=4, relay=True, extra=6
    )
    # The fourth ballot is already final when the first cross-group send occurs.
    assert not fast.first_majority and not fast.completed(1)
    for turns, interval in [(4, 15000), (6, 10000)]:
        result = run(
            case, 42, turns, interval, 0, 4, relay=True, extra=60000 // interval
        )
        assert result.first_majority
        assert result.deadlines[0] == (60000, 5)
        assert result.deadlines[-1] == (60000 + 3 * interval, 5)
        assert result.on_time(3) and result.on_time(4)
        assert not result.on_time(5)


def test_split_stops_between_turns():
    from valins.elections import Network

    for interval in (10000, 15000):
        network = Network(Case("split", split_ms=20000), 42, interval, 0, True)
        assert network.link(19999, 0, 2, 0) is None
        assert network.link(20000, 0, 2, 0) == 20000
