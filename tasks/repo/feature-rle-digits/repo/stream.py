"""Line-oriented helpers built on rle."""
from rle import decode, encode


def encode_lines(lines):
    """Encode every line independently."""
    return [encode(line) for line in lines]


def decode_lines(lines):
    return [decode(line) for line in lines]


def ratio(text):
    """Encoded length divided by original length (1.0 for empty text)."""
    if not text:
        return 1.0
    return len(encode(text)) / len(text)
