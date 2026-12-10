"""Greedy word wrapping for CLI help text."""


def wrap(text, width):
    """Wrap text into lines of at most `width` characters."""
    if not isinstance(width, int) or isinstance(width, bool) or width < 1:
        raise ValueError("width must be a positive int")
    lines = []
    current = ""
    for word in text.split():
        if current and len(current) + 1 + len(word) <= width:
            current += " " + word
            continue
        if current:
            lines.append(current)
            current = ""
        while len(word) > width:
            lines.append(word[:width])
            word = word[width:]
        current = word
    if current:
        lines.append(current)
    return lines


def longest_line(lines):
    """Length of the longest line (0 for no lines)."""
    return max((len(line) for line in lines), default=0)
