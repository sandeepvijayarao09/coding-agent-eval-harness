from convert import convert
from roman import from_roman, to_roman


def _rejects(s):
    try:
        from_roman(s)
    except ValueError:
        return
    raise AssertionError(f"{s!r} should be rejected")


def test_zero_and_out_of_range():
    for n in (0, -1, 4000):
        try:
            to_roman(n)
        except ValueError:
            pass
        else:
            raise AssertionError(n)


def test_type_errors():
    for bad in (True, 3.0, "5"):
        try:
            to_roman(bad)
        except TypeError:
            pass
        else:
            raise AssertionError(bad)
    try:
        from_roman(5)
    except TypeError:
        pass
    else:
        raise AssertionError("from_roman(5)")


def test_rejects_repeated_five_symbols():
    for s in ("VV", "LL", "DD", "VVV"):
        _rejects(s)


def test_rejects_invalid_subtractive_pairs():
    for s in ("IC", "IL", "XM", "VX", "IIX", "XXC", "IXI"):
        _rejects(s)


def test_rejects_empty_lowercase_and_junk():
    for s in ("", "xiv", "Xiv", "XIV ", "ABC", "MMMM"):
        _rejects(s)


def test_known_values():
    assert from_roman("MCMXCIV") == 1994
    assert from_roman("MMMCMXCIX") == 3999
    assert to_roman(3999) == "MMMCMXCIX"
    assert to_roman(1) == "I"


def test_full_round_trip():
    for n in range(1, 4000):
        assert from_roman(to_roman(n)) == n


def test_convert_dispatch():
    assert convert("42") == "XLII"
    assert convert("XLII") == "42"
    try:
        convert("0")
    except ValueError:
        pass
    else:
        raise AssertionError("convert('0')")
