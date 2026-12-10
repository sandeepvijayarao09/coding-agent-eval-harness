from decimal import Decimal as D

from money import allocate, split_even


def _raises(exc, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc:
        return True
    raise AssertionError(f"{fn.__name__}{args} did not raise {exc.__name__}")


def test_negative_split_sums_exactly():
    shares = split_even("-1.00", 3)
    assert shares == [D("-0.34"), D("-0.33"), D("-0.33")]
    assert sum(shares) == D("-1.00")


def test_split_sum_invariant_and_quantized():
    for amount, n in [("0.01", 7), ("100.00", 6), ("-7.77", 4), ("12345.67", 13)]:
        shares = split_even(amount, n)
        assert sum(shares) == D(amount), (amount, n)
        assert all(s.as_tuple().exponent == -2 for s in shares)
        assert max(shares) - min(shares) <= D("0.01")


def test_more_parts_than_units():
    assert split_even("0.02", 3) == [D("0.01"), D("0.01"), D("0.00")]


def test_places_zero():
    assert split_even(10, 4, places=0) == [D(3), D(3), D(2), D(2)]
    assert allocate(10, [1, 1, 1], places=0) == [D(4), D(3), D(3)]


def test_invalid_inputs():
    _raises(TypeError, split_even, 1.5, 2)
    _raises(ValueError, split_even, "1.005", 2)
    _raises(ValueError, split_even, "1.00", 0)
    _raises(TypeError, allocate, 0.1, [1])


def test_allocate_largest_remainder():
    assert allocate("1.00", [1, 2]) == [D("0.33"), D("0.67")]
    assert allocate("10.00", [3, 3, 4]) == [D("3.00"), D("3.00"), D("4.00")]
    assert allocate("0.05", [1, 1, 1, 1, 1, 1]) == [D("0.01")] * 5 + [D("0.00")]


def test_allocate_tie_breaks_by_lower_index():
    assert allocate("0.10", [1, 2, 1, 2]) == [D("0.02"), D("0.03"), D("0.02"), D("0.03")]
    assert allocate("0.02", [1, 1, 1]) == [D("0.01"), D("0.01"), D("0.00")]


def test_allocate_zero_weight_gets_zero():
    assert allocate("10", [0, 1, 1]) == [D("0.00"), D("5.00"), D("5.00")]
    assert allocate("0.01", [0, 1, 1]) == [D("0.00"), D("0.01"), D("0.00")]


def test_allocate_bad_weights():
    _raises(ValueError, allocate, "1", [])
    _raises(ValueError, allocate, "1", [0, 0])
    _raises(ValueError, allocate, "1", [1, -1])


def test_allocate_negative_amount():
    shares = allocate("-1.00", [1, 1, 1])
    assert shares == [D("-0.34"), D("-0.33"), D("-0.33")]
    assert sum(allocate("-10.01", [2, 3, 5])) == D("-10.01")
