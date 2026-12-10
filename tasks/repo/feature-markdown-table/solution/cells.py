"""Convert Python values into Markdown table cell text."""


def to_cell(value):
    """None -> '', bools -> 'yes'/'no', everything else -> str(value)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def escape_cell(text):
    """Escape characters that would break a Markdown table cell."""
    return text.replace("|", "\\|")
