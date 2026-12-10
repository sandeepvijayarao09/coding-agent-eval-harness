from intervals import merge
from stats import gaps, total_covered


def test_touching_intervals_merge():
    assert merge([(1, 2), (2, 3)]) == [(1, 3)]
    assert merge([(1, 2), (3, 4)]) == [(1, 2), (3, 4)]


def test_contained_interval_does_not_shrink():
    assert merge([(1, 10), (2, 3)]) == [(1, 10)]
    assert merge([(2, 3), (1, 10), (4, 12)]) == [(1, 12)]


def test_empty_and_single():
    assert merge([]) == []
    assert merge([(3, 3)]) == [(3, 3)]


def test_invalid_interval_raises():
    try:
        merge([(1, 2), (5, 4)])
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_input_not_mutated():
    data = [(5, 6), (1, 2), (2, 3)]
    snapshot = list(data)
    merge(data)
    assert data == snapshot


def test_lists_accepted_tuples_returned():
    out = merge([[4, 6], [0, 1], [1, 2]])
    assert out == [(0, 2), (4, 6)]
    assert all(type(x) is tuple for x in out)


def test_negative_and_point_intervals():
    assert merge([(-5, -1), (-1, -1), (0, 0), (-10, -6)]) == [(-10, -6), (-5, -1), (0, 0)]


def test_stats_use_merge():
    data = [(5, 8), (0, 2), (1, 3), (7, 10)]
    assert total_covered(data) == 3 + 5
    assert gaps(data) == [(3, 5)]
