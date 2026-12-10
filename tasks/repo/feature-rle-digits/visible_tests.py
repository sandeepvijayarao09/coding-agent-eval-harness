from rle import decode, encode


def test_encode_escapes_digits():
    assert encode("aa11") == "2a2\\1"


def test_round_trip_with_digits():
    s = "order 1001 shipped 22 items"
    assert decode(encode(s)) == s
