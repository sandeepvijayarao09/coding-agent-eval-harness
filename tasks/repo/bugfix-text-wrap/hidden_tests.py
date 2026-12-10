from paragraphs import fill, wrap_paragraphs
from wrap import longest_line, wrap


def test_long_word_is_chunked():
    assert wrap("abcdefgh", 3) == ["abc", "def", "gh"]
    assert wrap("abcdef", 3) == ["abc", "def"]


def test_long_word_starts_new_line():
    assert wrap("hi abcdefgh", 4) == ["hi", "abcd", "efgh"]


def test_last_chunk_continues_with_next_word():
    assert wrap("abcdefg x", 3) == ["abc", "def", "g x"]
    assert wrap("abcdefg xy", 3) == ["abc", "def", "g", "xy"]


def test_whitespace_runs_collapse():
    assert wrap("a  b\tc\nd   ", 80) == ["a b c d"]
    assert wrap("  lead and trail  ", 9) == ["lead and", "trail"]


def test_empty_and_blank_text():
    assert wrap("", 5) == []
    assert wrap(" \t\n ", 5) == []


def test_invalid_width():
    for w in (0, -3, 2.5, None):
        try:
            wrap("abc", w)
        except ValueError:
            pass
        else:
            raise AssertionError(w)


def test_width_one():
    assert wrap("ab c", 1) == ["a", "b", "c"]


def test_unicode_counted_by_code_points():
    assert wrap("héllo wörld ñ", 7) == ["héllo", "wörld ñ"]


def test_never_exceeds_width():
    text = ("Lorem ipsum dolor sit amet, consectetur adipiscing elit, "
            "https://example.com/a/very/long/path/that/will/not/fit sed do eiusmod "
            "tempor incididunt ut labore et dolore magna aliqua.")
    for width in range(1, 40):
        lines = wrap(text, width)
        assert longest_line(lines) <= width, width
        assert "".join(lines).replace(" ", "") == text.replace(" ", "")


def test_paragraph_helpers():
    text = "first  para here\n\n\nsecond para"
    assert wrap_paragraphs(text, 10) == ["first para", "here", "", "second", "para"]
    assert fill("aaa bbb ccc", 7) == "aaa bbb\nccc"
