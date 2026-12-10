from csvline import parse_line


def test_doubled_quotes_unescape():
    assert parse_line('"say ""hi""",x') == ['say "hi"', "x"]


def test_simple_fields():
    assert parse_line("a,b,c") == ["a", "b", "c"]
    assert parse_line('"a,b",c') == ["a,b", "c"]
