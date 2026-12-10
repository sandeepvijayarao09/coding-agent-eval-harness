"""Utilities for closed integer intervals represented as (start, end) tuples."""


def _check(interval):
    start, end = interval
    if start > end:
        raise ValueError(f"invalid interval {interval!r}: start > end")
    return start, end


def merge(intervals):
    """Merge overlapping or touching intervals into a sorted, disjoint list."""
    checked = sorted(_check(interval) for interval in intervals)
    result = []
    for start, end in checked:
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(result[-1][1], end))
        else:
            result.append((start, end))
    return result


def overlaps(a, b):
    """Return True if closed intervals a and b share at least one point."""
    a_start, a_end = _check(a)
    b_start, b_end = _check(b)
    return a_start <= b_end and b_start <= a_end


def contains(interval, point):
    """Return True if point lies inside the closed interval."""
    start, end = _check(interval)
    return start <= point <= end
