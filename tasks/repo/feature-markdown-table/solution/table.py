"""Render GitHub-flavoured Markdown tables."""
from cells import escape_cell, to_cell

MIN_WIDTH = 3
ALIGNMENTS = (None, "left", "right", "center")


def _widths(header, body):
    widths = [max(MIN_WIDTH, len(h)) for h in header]
    for row in body:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    return widths


def _line(cells):
    return "| " + " | ".join(cells) + " |"


def _pad(text, width, how):
    gap = width - len(text)
    if how == "right":
        return " " * gap + text
    if how == "center":
        left = gap // 2
        return " " * left + text + " " * (gap - left)
    return text + " " * gap


def _separator(width, how):
    if how == "left":
        return ":" + "-" * (width - 1)
    if how == "right":
        return "-" * (width - 1) + ":"
    if how == "center":
        return ":" + "-" * (width - 2) + ":"
    return "-" * width


def render_table(headers, rows, align=None):
    """Return the Markdown source for a table with the given headers and rows."""
    header = [escape_cell(to_cell(h)) for h in headers]
    body = []
    for row in rows:
        row = [escape_cell(to_cell(v)) for v in row]
        if len(row) != len(header):
            raise ValueError(f"row has {len(row)} cells, expected {len(header)}")
        body.append(row)
    if align is None:
        align = [None] * len(header)
    else:
        align = list(align)
        if len(align) != len(header):
            raise ValueError(f"align has {len(align)} entries, expected {len(header)}")
        for a in align:
            if a not in ALIGNMENTS:
                raise ValueError(f"invalid alignment {a!r}")
    widths = _widths(header, body)
    lines = [_line(_pad(h, w, a) for h, w, a in zip(header, widths, align))]
    lines.append(_line(_separator(w, a) for w, a in zip(widths, align)))
    for row in body:
        lines.append(_line(_pad(c, w, a) for c, w, a in zip(row, widths, align)))
    return "\n".join(lines)


def render_records(records, columns=None):
    """Render a list of dicts; columns default to the keys of the first record."""
    if not records:
        return ""
    columns = list(columns or records[0].keys())
    rows = [[rec.get(c) for c in columns] for rec in records]
    return render_table(columns, rows)
