"""JSON Pointer (RFC 6901) helpers for plain Python JSON-like documents."""
import re

from errors import PointerError

_BAD_ESCAPE = re.compile(r"~(?![01])")
_INDEX = re.compile(r"0|[1-9][0-9]*")


def unescape(token):
    """Decode ~1 -> '/' and ~0 -> '~' in a single reference token."""
    if _BAD_ESCAPE.search(token):
        raise PointerError(f"invalid escape sequence in {token!r}")
    return token.replace("~1", "/").replace("~0", "~")


def parse_pointer(pointer):
    """Split a pointer string into a list of unescaped reference tokens."""
    if not isinstance(pointer, str):
        raise TypeError("pointer must be a str")
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise PointerError(f"pointer must start with '/': {pointer!r}")
    return [unescape(t) for t in pointer[1:].split("/")]


def _array_index(token, length):
    if token == "-":
        raise PointerError("'-' refers to the nonexistent element after the last one")
    if not _INDEX.fullmatch(token):
        raise PointerError(f"invalid array index {token!r}")
    index = int(token)
    if index >= length:
        raise PointerError(f"array index {index} out of range")
    return index


def _step(node, token):
    if isinstance(node, dict):
        if token not in node:
            raise PointerError(f"key {token!r} not found")
        return node[token]
    if isinstance(node, list):
        return node[_array_index(token, len(node))]
    raise PointerError(f"cannot descend into {type(node).__name__}")


def get(doc, pointer):
    """Return the value referenced by pointer inside doc."""
    node = doc
    for token in parse_pointer(pointer):
        node = _step(node, token)
    return node


def exists(doc, pointer):
    """True if pointer resolves inside doc."""
    try:
        get(doc, pointer)
    except PointerError:
        return False
    return True
