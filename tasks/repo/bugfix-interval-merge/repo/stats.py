"""Coverage statistics over interval collections."""
from intervals import merge


def total_covered(intervals):
    """Total length covered by the union of the intervals (sum of end - start)."""
    return sum(end - start for start, end in merge(intervals))


def gaps(intervals):
    """Return the uncovered gaps between merged intervals as (end, next_start) pairs."""
    merged = merge(intervals)
    return [(a[1], b[0]) for a, b in zip(merged, merged[1:])]
