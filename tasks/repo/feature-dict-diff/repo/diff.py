"""Structural diff between nested dicts.

A change is a tuple (op, path, old_value, new_value) where op is one of
"add", "remove", "change" and path is a tuple of keys from the root.
"""


def diff(old, new):
    """Return the list of changes turning `old` into `new`."""
    raise NotImplementedError


def apply_diff(old, changes):
    """Return a new dict equal to `old` with `changes` applied."""
    raise NotImplementedError
