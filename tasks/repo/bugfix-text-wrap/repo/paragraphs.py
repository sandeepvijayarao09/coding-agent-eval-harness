"""Paragraph-aware helpers on top of wrap()."""
from wrap import wrap


def split_paragraphs(text):
    """Split text on blank (empty or whitespace-only) lines into paragraph strings."""
    paragraphs = []
    buf = []
    for line in text.splitlines():
        if line.strip():
            buf.append(line)
        elif buf:
            paragraphs.append(" ".join(buf))
            buf = []
    if buf:
        paragraphs.append(" ".join(buf))
    return paragraphs


def wrap_paragraphs(text, width):
    """Wrap each paragraph separately; paragraphs are separated by one empty line."""
    out = []
    for i, paragraph in enumerate(split_paragraphs(text)):
        if i:
            out.append("")
        out.extend(wrap(paragraph, width))
    return out


def fill(text, width):
    """Wrap text and join the lines with newlines."""
    return "\n".join(wrap(text, width))
