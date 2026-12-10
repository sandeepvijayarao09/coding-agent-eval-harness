from errors import PointerError
from pointer import format_pointer, get, parse_pointer, set_value


def _raises(fn, *args):
    try:
        fn(*args)
    except PointerError:
        return
    raise AssertionError(f"{args!r} should raise PointerError")


def test_add_new_key_and_nested():
    doc = {"a": {}}
    set_value(doc, "/a/new", [1])
    set_value(doc, "/a/new/0", "x")
    assert doc == {"a": {"new": ["x"]}}


def test_list_append_dash_and_len():
    doc = {"xs": [1, 2]}
    set_value(doc, "/xs/-", 3)
    set_value(doc, "/xs/3", 4)
    set_value(doc, "/xs/0", 0)
    assert doc == {"xs": [0, 2, 3, 4]}


def test_list_index_out_of_range():
    doc = {"xs": [1, 2]}
    _raises(set_value, doc, "/xs/3", 9)
    assert doc == {"xs": [1, 2]}


def test_invalid_list_tokens():
    for tok in ("01", "-1", "+1", "1.0", "x", ""):
        _raises(set_value, [10, 20], "/" + tok, 0)


def test_missing_parent_not_created():
    doc = {"a": 1}
    _raises(set_value, doc, "/b/c", 1)
    _raises(set_value, doc, "/a/c", 1)
    _raises(set_value, {"s": "str"}, "/s/0", 1)
    _raises(set_value, {"n": None}, "/n/k", 1)
    assert doc == {"a": 1}


def test_root_pointer_returns_value():
    doc = {"a": 1}
    assert set_value(doc, "", [1, 2]) == [1, 2]
    assert doc == {"a": 1}


def test_escaped_keys_on_set():
    doc = {}
    set_value(doc, "/a~1b", 1)
    set_value(doc, "/m~0n", 2)
    set_value(doc, "/", 3)
    assert doc == {"a/b": 1, "m~n": 2, "": 3}
    assert get(doc, "/a~1b") == 1


def test_malformed_pointers_on_set():
    _raises(set_value, {}, "a", 1)
    _raises(set_value, {}, "/a~2", 1)
    _raises(set_value, {}, "/a~", 1)


def test_format_pointer_edge_cases():
    assert format_pointer([]) == ""
    assert format_pointer([""]) == "/"
    assert format_pointer(["~1"]) == "/~01"
    assert format_pointer(["~", "/", "0"]) == "/~0/~1/0"


def test_format_parse_round_trip():
    samples = [[], [""], ["", ""], ["~1"], ["a/b/c"], ["~0~1", "/~"], ["ünï", "ç/ö"], ["-", "01"]]
    for tokens in samples:
        assert parse_pointer(format_pointer(tokens)) == tokens, tokens


def test_unicode_keys():
    doc = {"ключ": {"値": 1}}
    set_value(doc, format_pointer(["ключ", "値"]), 2)
    assert doc == {"ключ": {"値": 2}}
