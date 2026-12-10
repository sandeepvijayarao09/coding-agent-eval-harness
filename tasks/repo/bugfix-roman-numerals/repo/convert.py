"""Command-line style dispatcher: numbers become numerals and vice versa."""
import sys

from roman import from_roman, to_roman


def convert(token):
    """Convert '42' -> 'XLII' and 'XLII' -> '42'."""
    token = token.strip()
    if token.isdigit():
        return to_roman(int(token))
    return str(from_roman(token))


def main(argv):
    for token in argv:
        try:
            print(convert(token))
        except (TypeError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
