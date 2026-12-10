from stopwords import DEFAULT_STOPWORDS
from wordfreq import top_words


def test_ties_alphabetical():
    assert top_words("pear apple pear apple fig", 3) == [("apple", 2), ("pear", 2), ("fig", 1)]
    assert top_words("z y x", 2) == [("x", 1), ("y", 1)]


def test_n_larger_than_distinct():
    assert top_words("one two two", 10) == [("two", 2), ("one", 1)]


def test_n_zero_and_empty_text():
    assert top_words("a a b", 0) == []
    assert top_words("", 5) == []
    assert top_words("  ...  ", 5) == []


def test_negative_n_raises():
    try:
        top_words("a", -1)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_case_insensitive_counting():
    assert top_words("The the THE cat", 1) == [("the", 3)]


def test_stopwords_case_insensitive():
    text = "The cat and the hat and THE bat"
    assert top_words(text, 2, stopwords=["The", "AND"]) == [("bat", 1), ("cat", 1)]
    assert top_words(text, 1, stopwords=iter(["the"])) == [("and", 2)]


def test_default_stopwords_not_applied_implicitly():
    assert top_words("the the dog", 1) == [("the", 2)]
    assert top_words("the the dog", 1, stopwords=DEFAULT_STOPWORDS) == [("dog", 1)]


def test_apostrophes_and_result_types():
    out = top_words("Don't stop. don't 'quote'", 3)
    assert out == [("don't", 2), ("quote", 1), ("stop", 1)]
    assert all(isinstance(item, tuple) for item in out)
