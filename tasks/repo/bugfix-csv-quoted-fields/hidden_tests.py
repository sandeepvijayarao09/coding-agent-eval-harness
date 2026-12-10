from csvline import format_line, parse_line
from errors import CsvError


def test_trailing_empty_field_kept():
    assert parse_line("a,b,") == ["a", "b", ""]
    assert parse_line('"a",') == ["a", ""]


def test_only_delimiters():
    assert parse_line(",") == ["", ""]
    assert parse_line(",,") == ["", "", ""]
    assert parse_line("") == [""]
    assert parse_line("a,,b") == ["a", "", "b"]


def test_empty_quoted_field():
    assert parse_line('""') == [""]
    assert parse_line('"",""') == ["", ""]
    assert parse_line('""""') == ['"']


def test_unterminated_quote_raises():
    for bad in ['"abc', 'a,"b', '"a""']:
        try:
            parse_line(bad)
        except CsvError:
            pass
        else:
            raise AssertionError(bad)


def test_garbage_after_closing_quote_raises():
    try:
        parse_line('"a"b,c')
    except CsvError as exc:
        assert isinstance(exc, ValueError)
    else:
        raise AssertionError("expected CsvError")


def test_unquoted_whitespace_and_inner_quotes_verbatim():
    assert parse_line(" a , b ") == [" a ", " b "]
    assert parse_line('a"b,c') == ['a"b', "c"]


def test_custom_delimiter():
    assert parse_line('x;"y;z";', delimiter=";") == ["x", "y;z", ""]


def test_format_doubles_quotes():
    assert format_line(['say "hi"', "x"]) == '"say ""hi""",x'
    assert format_line(["a,b", "plain", ""]) == '"a,b",plain,'


def test_round_trip():
    samples = [['say "hi"', "x"], ["", ""], ["a,b", '"', "line\nbreak", ""],
               [" padded ", 'q"q', ","], [""]]
    for fields in samples:
        assert parse_line(format_line(fields)) == fields, fields
    assert parse_line(format_line(["a;b", "c"], ";"), ";") == ["a;b", "c"]
