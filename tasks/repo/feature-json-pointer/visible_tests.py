from pointer import format_pointer, set_value


def test_set_existing_key():
    doc = {"a": {"b": 1}}
    out = set_value(doc, "/a/b", 2)
    assert out is doc
    assert doc == {"a": {"b": 2}}


def test_format_pointer_escapes():
    assert format_pointer(["a/b", "m~n"]) == "/a~1b/m~0n"
