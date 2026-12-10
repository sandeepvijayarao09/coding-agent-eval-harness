"""Parse and format a single CSV record (RFC 4180 style quoting)."""
from errors import CsvError

QUOTE = '"'


def parse_line(line, delimiter=","):
    """Split one CSV record into a list of field strings."""
    if len(delimiter) != 1 or delimiter == QUOTE:
        raise ValueError("delimiter must be a single non-quote character")
    fields = []
    i = 0
    n = len(line)
    while True:
        if i < n and line[i] == QUOTE:
            i += 1
            buf = []
            while True:
                if i >= n:
                    raise CsvError("unterminated quoted field")
                ch = line[i]
                if ch == QUOTE:
                    if i + 1 < n and line[i + 1] == QUOTE:
                        buf.append(QUOTE)
                        i += 2
                        continue
                    i += 1
                    break
                buf.append(ch)
                i += 1
            fields.append("".join(buf))
            if i == n:
                return fields
            if line[i] != delimiter:
                raise CsvError(f"unexpected character after closing quote at {i}")
            i += 1
        else:
            j = line.find(delimiter, i)
            if j == -1:
                fields.append(line[i:])
                return fields
            fields.append(line[i:j])
            i = j + 1


def _needs_quotes(field, delimiter):
    return any(c in field for c in (delimiter, QUOTE, "\n", "\r"))


def format_line(fields, delimiter=","):
    """Join fields into one CSV record, quoting where necessary."""
    out = []
    for field in fields:
        field = str(field)
        if _needs_quotes(field, delimiter):
            out.append(QUOTE + field.replace(QUOTE, QUOTE * 2) + QUOTE)
        else:
            out.append(field)
    return delimiter.join(out)
