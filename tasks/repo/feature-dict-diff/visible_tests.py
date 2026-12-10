from diff import apply_diff, diff


def test_basic_diff():
    old = {"a": 1, "b": 2}
    new = {"a": 1, "b": 3, "c": 4}
    assert diff(old, new) == [("change", ("b",), 2, 3), ("add", ("c",), None, 4)]


def test_apply_round_trip_simple():
    old = {"a": 1}
    new = {"a": 2, "b": {"c": 3}}
    assert apply_diff(old, diff(old, new)) == new
