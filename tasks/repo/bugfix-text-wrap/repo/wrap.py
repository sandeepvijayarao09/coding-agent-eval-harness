"""Greedy word wrapping for CLI help text."""


def wrap(text, width):
    """Wrap text into lines of at most `width` characters."""
    if not isinstance(width, int) or width < 1:
        raise ValueError("width must be a positive int")
    words = text.split(" ")
    lines = []
    current = ""
    for word in words:
        if not current:
            current = word
        elif len(current) + 1 + len(word) < width:
            current += " " + word
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def longest_line(lines):
    """Length of the longest line (0 for no lines)."""
    return max((len(line) for line in lines), default=0)
