from decimal import Decimal as D

from money import allocate, split_even


def test_leftover_goes_to_first_parts():
    assert split_even("10.00", 3) == [D("3.34"), D("3.33"), D("3.33")]


def test_even_split_without_leftover():
    assert split_even("9", 3) == [D("3.00")] * 3


def test_allocate_equal_weights_tie_goes_first():
    assert allocate("100", [1, 1, 1]) == [D("33.34"), D("33.33"), D("33.33")]
