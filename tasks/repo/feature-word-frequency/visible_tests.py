from wordfreq import top_words


def test_top_words_basic():
    assert top_words("b a b c b a", 2) == [("b", 3), ("a", 2)]
