"""Convenience helpers built on csvline."""
from csvline import parse_line


def read_records(text, delimiter=","):
    """Parse every non-empty line of text into a list of fields."""
    return [parse_line(line, delimiter) for line in text.splitlines() if line]


def read_dicts(text, delimiter=","):
    """Use the first record as a header and return one dict per remaining record."""
    records = read_records(text, delimiter)
    if not records:
        return []
    header, rows = records[0], records[1:]
    return [dict(zip(header, row)) for row in rows]
