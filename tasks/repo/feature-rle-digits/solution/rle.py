"""Run-length encoding: 'aaab' <-> '3ab'."""

ESCAPE = "\\"
_ASCII_DIGITS = frozenset("0123456789")


def _runs(text):
    i = 0
    n = len(text)
    while i < n:
        j = i
        while j < n and text[j] == text[i]:
            j += 1
        yield text[i], j - i
        i = j


def _needs_escape(ch):
    return ch in _ASCII_DIGITS or ch == ESCAPE


def encode(text):
    """Encode text as <count><char> runs (count omitted when 1)."""
    out = []
    for ch, count in _runs(text):
        if count > 1:
            out.append(str(count))
        if _needs_escape(ch):
            out.append(ESCAPE)
        out.append(ch)
    return "".join(out)


def decode(data):
    """Invert encode()."""
    out = []
    i = 0
    n = len(data)
    while i < n:
        j = i
        while j < n and data[j] in _ASCII_DIGITS:
            j += 1
        if j == n:
            raise ValueError("count without a character at end of input")
        count_text = data[i:j]
        if count_text:
            if count_text[0] == "0" or count_text == "1":
                raise ValueError(f"invalid count {count_text!r}")
            count = int(count_text)
        else:
            count = 1
        if data[j] == ESCAPE:
            j += 1
            if j == n:
                raise ValueError("dangling escape at end of input")
        out.append(data[j] * count)
        i = j + 1
    return "".join(out)
