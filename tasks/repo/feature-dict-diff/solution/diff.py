"""Structural diff between nested dicts.

A change is a tuple (op, path, old_value, new_value) where op is one of
"add", "remove", "change" and path is a tuple of keys from the root.
"""
import copy


def _diff(old, new, prefix, out):
    for key, old_value in old.items():
        path = prefix + (key,)
        if key not in new:
            out.append(("remove", path, old_value, None))
            continue
        new_value = new[key]
        if isinstance(old_value, dict) and isinstance(new_value, dict):
            _diff(old_value, new_value, path, out)
        elif old_value != new_value:
            out.append(("change", path, old_value, new_value))
    for key, new_value in new.items():
        if key not in old:
            out.append(("add", prefix + (key,), None, new_value))


def diff(old, new):
    """Return the list of changes turning `old` into `new`."""
    out = []
    _diff(old, new, (), out)
    return out


def apply_diff(old, changes):
    """Return a new dict equal to `old` with `changes` applied."""
    result = copy.deepcopy(old)
    for op, path, _old_value, new_value in changes:
        if op not in ("add", "remove", "change"):
            raise ValueError(f"unknown op {op!r}")
        parent = result
        for key in path[:-1]:
            parent = parent[key]
            if not isinstance(parent, dict):
                raise KeyError(path)
        last = path[-1]
        if op == "remove":
            del parent[last]
        else:
            parent[last] = copy.deepcopy(new_value)
    return result
