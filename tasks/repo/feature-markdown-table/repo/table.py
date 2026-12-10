"""Render GitHub-flavoured Markdown tables."""
from cells import to_cell

MIN_WIDTH = 3


def _widths(header, body):
    widths = [max(MIN_WIDTH, len(h)) for h in header]
    for row in body:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    return widths


def _line(cells):
    return "| " + " | ".join(cells) + " |"


def render_table(headers, rows):
    """Return the Markdown source for a table with the given headers and rows."""
    header = [to_cell(h) for h in headers]
    body = []
    for row in rows:
        row = [to_cell(v) for v in row]
        if len(row) != len(header):
            raise ValueError(f"row has {len(row)} cells, expected {len(header)}")
        body.append(row)
    widths = _widths(header, body)
    lines = [_line(h.ljust(w) for h, w in zip(header, widths))]
    lines.append(_line("-" * w for w in widths))
    for row in body:
        lines.append(_line(c.ljust(w) for c, w in zip(row, widths)))
    return "\n".join(lines)


def render_records(records, columns=None):
    """Render a list of dicts; columns default to the keys of the first record."""
    if not records:
        return ""
    columns = list(columns or records[0].keys())
    rows = [[rec.get(c) for c in columns] for rec in records]
    return render_table(columns, rows)
