"""Strict conversion between integers and Roman numerals (1..3999)."""

_NUMERALS = [
    (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
    (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
    (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
]
_SYMBOLS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}

MIN_VALUE = 1
MAX_VALUE = 3999


def to_roman(n):
    """Return the canonical Roman numeral for n."""
    if not isinstance(n, int) or isinstance(n, bool):
        raise TypeError("expected an int")
    if n < MIN_VALUE or n > MAX_VALUE:
        raise ValueError(f"{n} is out of range {MIN_VALUE}..{MAX_VALUE}")
    out = []
    for value, symbol in _NUMERALS:
        count, n = divmod(n, value)
        out.append(symbol * count)
    return "".join(out)


def from_roman(s):
    """Parse a canonical Roman numeral and return its integer value."""
    if not isinstance(s, str):
        raise TypeError("expected a str")
    if not s:
        raise ValueError("empty Roman numeral")
    total = 0
    prev = 0
    for ch in reversed(s):
        if ch not in _SYMBOLS:
            raise ValueError(f"invalid Roman numeral character {ch!r}")
        value = _SYMBOLS[ch]
        if value < prev:
            total -= value
        else:
            total += value
            prev = value
    if not MIN_VALUE <= total <= MAX_VALUE or to_roman(total) != s:
        raise ValueError(f"{s!r} is not a canonical Roman numeral")
    return total
