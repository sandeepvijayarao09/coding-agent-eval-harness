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


def escape(token):
    """Encode '~' -> ~0 and '/' -> ~1 (in that order)."""
    return token.replace("~", "~0").replace("/", "~1")


def parse_pointer(pointer):
    """Split a pointer string into a list of unescaped reference tokens."""
    if not isinstance(pointer, str):
        raise TypeError("pointer must be a str")
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise PointerError(f"pointer must start with '/': {pointer!r}")
    return [unescape(t) for t in pointer[1:].split("/")]


def format_pointer(tokens):
    """Build a pointer string from a list of reference tokens."""
    return "".join("/" + escape(t) for t in tokens)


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


def set_value(doc, pointer, value):
    """Set the location referenced by pointer to value (in place); return the document."""
    tokens = parse_pointer(pointer)
    if not tokens:
        return value
    parent = doc
    for token in tokens[:-1]:
        parent = _step(parent, token)
    last = tokens[-1]
    if isinstance(parent, dict):
        parent[last] = value
    elif isinstance(parent, list):
        if last == "-":
            parent.append(value)
        else:
            if not _INDEX.fullmatch(last):
                raise PointerError(f"invalid array index {last!r}")
            index = int(last)
            if index < len(parent):
                parent[index] = value
            elif index == len(parent):
                parent.append(value)
            else:
                raise PointerError(f"array index {index} out of range")
    else:
        raise PointerError(f"cannot set a member of {type(parent).__name__}")
    return doc


def exists(doc, pointer):
    """True if pointer resolves inside doc."""
    try:
        get(doc, pointer)
    except PointerError:
        return False
    return True
