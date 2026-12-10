from rle import decode, encode
from stream import encode_lines, ratio


def _raises(data):
    try:
        decode(data)
    except ValueError:
        return
    raise AssertionError(f"decode({data!r}) should raise ValueError")


def test_encode_examples():
    assert encode("") == ""
    assert encode("aaab") == "3ab"
    assert encode("a" * 12) == "12a"
    assert encode("1") == "\\1"
    assert encode("1111") == "4\\1"
    assert encode("0000000000") == "10\\0"


def test_backslash_escaped():
    assert encode("\\") == "\\\\"
    assert encode("\\\\\\") == "3\\\\"
    assert decode("3\\\\") == "\\\\\\"


def test_decode_escapes():
    assert decode("\\x") == "x"
    assert decode("3\\1") == "111"
    assert decode("12\\5b") == "5" * 12 + "b"
    assert decode("2a2\\1") == "aa11"


def test_non_ascii_numerals_are_ordinary():
    assert encode("٣٣") == "2٣"
    assert decode("2٣") == "٣٣"
    assert encode("x²") == "x²"
    assert decode(encode("١٢٣4")) == "١٢٣4"


def test_decode_errors():
    for bad in ("3", "a3", "a\\", "3\\", "0a", "1a", "03a", "\\"):
        _raises(bad)


def test_multi_digit_counts_round_trip():
    s = "x" * 105 + "9" * 11 + "y"
    enc = encode(s)
    assert enc == "105x11\\9y"
    assert decode(enc) == s


def test_round_trip_many():
    samples = ["", "a", "ab", "aab", "1", "12", "112233", "\\\\n", "a\\1", "\n\n\t ",
               "2020-01-01 10:00:00", "\\0\\1", "zz99zz", "ü" * 3 + "7" * 3, "\\" * 25]
    for s in samples:
        assert decode(encode(s)) == s, s


def test_stream_helpers():
    assert encode_lines(["aa", "11"]) == ["2a", "2\\1"]
    assert ratio("1111") == 0.75
