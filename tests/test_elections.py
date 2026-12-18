import pytest

from valins.elections import Case, preferred, run


def test_heaviest_parent_before_child():
    tips = {0: (0, 1), 1: (0, 2), 2: (1, 1)}
    assert preferred((), tips, (30, 25, 45)) == (0, 1)
    assert preferred((1,), tips, (30, 25, 45)) == (1, 1)


def test_six_turn_pipeline():
    result = run(Case("normal"), 42)
    assert result.first_support == (55, 100, 100, 100, 100, 100)
    assert result.deadlines == ((60000, 5), (70000, 5), (80000, 5))
    assert result.first_majority


def test_partition():
    split = run(Case("split", split_turns=8), 42)
    assert split.deadlines == ((60000, 2),) and split.first_majority
    tied = run(Case("tie", weights=(25, 25, 20, 15, 15), split_turns=8), 42)
    assert tied.deadlines == ((60000, 0),) and not tied.first_majority
    assert run(Case("rejoin", split_turns=3), 42).deadlines[-1] == (80000, 5)


def test_missing_definitive_votes_and_offline_weight():
    no_delivery = run(Case("loss", loss=100), 42)
    assert no_delivery.first_majority and no_delivery.deadlines == ((60000, 0),)
    offline = run(Case("offline", weights=(70, 25, 20, 15, 10), offline=(0,)), 42)
    assert not offline.first_majority and offline.deadlines == ((60000, 0),)


@pytest.mark.parametrize("turns", [3, 4, 6])
def test_reproducible_late_votes(turns):
    case = Case("late", loss=20)
    for seed in range(20):
        result = run(case, seed, turns, 60000 // turns, 18000)
        assert result.deadlines[0][0] == 60000
        assert result == run(case, seed, turns, 60000 // turns, 18000)
