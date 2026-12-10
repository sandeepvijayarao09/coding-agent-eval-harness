import copy

from diff import apply_diff, diff
from report import render_changes


def test_nested_recursion_paths():
    old = {"db": {"host": "x", "port": 1}, "debug": False}
    new = {"db": {"host": "y", "port": 1, "user": "u"}, "debug": False}
    assert diff(old, new) == [("change", ("db", "host"), "x", "y"), ("add", ("db", "user"), None, "u")]


def test_order_old_keys_then_new_only_keys():
    old = {"z": 1, "a": {"k": 1}, "m": 2}
    new = {"n": 0, "a": {"k": 2, "j": 0}, "z": 9, "b": 5}
    assert diff(old, new) == [
        ("change", ("z",), 1, 9),
        ("change", ("a", "k"), 1, 2),
        ("add", ("a", "j"), None, 0),
        ("remove", ("m",), 2, None),
        ("add", ("n",), None, 0),
        ("add", ("b",), None, 5),
    ]


def test_dict_vs_non_dict_is_leaf_change():
    assert diff({"a": {"x": 1}}, {"a": [1]}) == [("change", ("a",), {"x": 1}, [1])]
    assert diff({"a": 5}, {"a": {}}) == [("change", ("a",), 5, {})]


def test_lists_compared_as_leaves_and_equality():
    assert diff({"l": [1, 2]}, {"l": [1, 2]}) == []
    assert diff({"l": [1, 2]}, {"l": [2, 1]}) == [("change", ("l",), [1, 2], [2, 1])]
    assert diff({"n": 1}, {"n": 1.0}) == []


def test_empty_and_identical():
    assert diff({}, {}) == []
    assert diff({"a": {}}, {"a": {}}) == []
    assert diff({"a": {"b": {"c": 1}}}, {"a": {"b": {"c": 1}}}) == []
    assert diff({}, {"a": {}}) == [("add", ("a",), None, {})]


def test_inputs_not_mutated():
    old = {"a": {"b": [1]}, "c": 1}
    new = {"a": {"b": [1, 2]}, "d": 2}
    o, n = copy.deepcopy(old), copy.deepcopy(new)
    changes = diff(old, new)
    result = apply_diff(old, changes)
    assert old == o and new == n
    result["a"]["b"].append(99)
    assert old == o and new == n


def test_apply_round_trip_complex():
    pairs = [
        ({"a": {"b": {"c": 1, "d": 2}}, "x": [1]}, {"a": {"b": {"c": 2}}, "y": None}),
        ({"k": {"deep": {"er": 1}}}, {"k": 3}),
        ({"k": 3}, {"k": {"deep": {"er": 1}}}),
        ({1: "int key", "s": {2: "two"}}, {1: "changed", "s": {}}),
    ]
    for a, b in pairs:
        assert apply_diff(a, diff(a, b)) == b


def test_apply_errors():
    try:
        apply_diff({"a": 1}, [("add", ("missing", "x"), None, 1)])
    except KeyError:
        pass
    else:
        raise AssertionError("missing parent")
    try:
        apply_diff({"a": 1}, [("remove", ("b",), None, None)])
    except KeyError:
        pass
    else:
        raise AssertionError("remove missing")
    try:
        apply_diff({"a": 1}, [("rename", ("a",), 1, 2)])
    except ValueError:
        pass
    else:
        raise AssertionError("bad op")


def test_report_integration():
    old = {"db": {"port": 1}, "gone": True}
    new = {"db": {"port": 2}, "new.key": "v"}
    assert render_changes(diff(old, new)) == "\n".join([
        "~ db.port: 1 -> 2",
        "- gone: True",
        "+ ['new.key']: 'v'",
    ])
