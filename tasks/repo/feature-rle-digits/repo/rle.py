"""Run-length encoding: 'aaab' <-> '3ab'."""


def _runs(text):
    i = 0
    n = len(text)
    while i < n:
        j = i
        while j < n and text[j] == text[i]:
            j += 1
        yield text[i], j - i
        i = j


def encode(text):
    """Encode text as <count><char> runs (count omitted when 1)."""
    if any(ch.isdigit() for ch in text):
        raise ValueError("digits are not supported")
    out = []
    for ch, count in _runs(text):
        out.append(f"{count}{ch}" if count > 1 else ch)
    return "".join(out)


def decode(data):
    """Invert encode()."""
    out = []
    i = 0
    n = len(data)
    while i < n:
        j = i
        while j < n and data[j].isdigit():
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
        out.append(data[j] * count)
        i = j + 1
    return "".join(out)
