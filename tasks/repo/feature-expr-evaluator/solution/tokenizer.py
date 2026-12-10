"""Turn an arithmetic expression into a list of tokens."""
import re


class ExprError(ValueError):
    """Raised for malformed expressions."""


_NUMBER = re.compile(r"\d+(?:\.\d+)?")
OPERATORS = {"+", "-", "*", "/", "%", "(", ")"}


class Token:
    __slots__ = ("kind", "value", "pos")

    def __init__(self, kind, value, pos):
        self.kind = kind  # "num", "op" or "end"
        self.value = value
        self.pos = pos

    def __repr__(self):
        return f"Token({self.kind}, {self.value!r}, {self.pos})"


def tokenize(text):
    tokens = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        m = _NUMBER.match(text, i)
        if m:
            raw = m.group()
            tokens.append(Token("num", float(raw) if "." in raw else int(raw), i))
            i = m.end()
            continue
        if text.startswith("**", i):
            tokens.append(Token("op", "**", i))
            i += 2
            continue
        if ch in OPERATORS:
            tokens.append(Token("op", ch, i))
            i += 1
            continue
        raise ExprError(f"unexpected character {ch!r} at {i}")
    tokens.append(Token("end", None, len(text)))
    return tokens
