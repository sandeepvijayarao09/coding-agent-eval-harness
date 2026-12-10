"""Human-readable rendering of diff() output."""
from paths import format_path

_SYMBOLS = {"add": "+", "remove": "-", "change": "~"}


def render_change(change):
    op, path, old, new = change
    where = format_path(path)
    if op == "add":
        return f"+ {where}: {new!r}"
    if op == "remove":
        return f"- {where}: {old!r}"
    return f"~ {where}: {old!r} -> {new!r}"


def render_changes(changes):
    """One line per change tuple (op, path, old_value, new_value)."""
    return "\n".join(render_change(c) for c in changes)


def summary(changes):
    counts = {op: 0 for op in _SYMBOLS}
    for op, *_ in changes:
        counts[op] += 1
    return ", ".join(f"{n} {op}" for op, n in counts.items() if n)
