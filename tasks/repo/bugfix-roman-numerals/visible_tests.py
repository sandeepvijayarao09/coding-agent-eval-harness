from roman import from_roman, to_roman


def test_rejects_repeated_i():
    try:
        from_roman("IIII")
    except ValueError:
        pass
    else:
        raise AssertionError("IIII must be rejected")


def test_round_trip_basic():
    assert to_roman(14) == "XIV"
    assert from_roman("XIV") == 14
