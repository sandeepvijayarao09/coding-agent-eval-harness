from wrap import wrap


def test_line_of_exact_width_fits():
    assert wrap("aaa bbb", 7) == ["aaa bbb"]


def test_simple_wrap():
    assert wrap("the quick brown fox", 10) == ["the quick", "brown fox"]
