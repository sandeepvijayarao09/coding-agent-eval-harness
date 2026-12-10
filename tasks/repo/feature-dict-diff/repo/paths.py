"""Key-path helpers for nested dicts."""


def format_path(path):
    """('db', 'port') -> 'db.port'; keys containing '.' are bracket-quoted."""
    parts = []
    for key in path:
        key = str(key)
        if "." in key or not key:
            parts.append("[" + repr(key) + "]")
        else:
            parts.append(key)
    return ".".join(parts)


def flatten(d, prefix=()):
    """Map every leaf path of nested dict d to its value."""
    out = {}
    for key, value in d.items():
        path = prefix + (key,)
        if isinstance(value, dict) and value:
            out.update(flatten(value, path))
        else:
            out[path] = value
    return out
