"""Split monetary amounts into parts without losing a single unit."""
from decimal import ROUND_DOWN, Decimal

from validation import to_decimal, unit_for


def split_even(amount, n, places=2):
    """Split amount into n near-equal parts; leftover units go to the first parts."""
    amount = to_decimal(amount, places)
    if not isinstance(n, int) or n < 1:
        raise ValueError("n must be a positive int")
    unit = unit_for(places)
    base = (amount / n).quantize(unit, rounding=ROUND_DOWN)
    leftover = int((amount - base * n) / unit)
    step = unit if leftover >= 0 else -unit
    shares = [base] * n
    for i in range(abs(leftover)):
        shares[i] += step
    return shares


def _weights(weights):
    ws = [Decimal(w) for w in weights]
    if not ws:
        raise ValueError("weights must not be empty")
    if any(w < 0 for w in ws):
        raise ValueError("weights must be non-negative")
    if sum(ws) == 0:
        raise ValueError("weights must not all be zero")
    return ws


def allocate(amount, weights, places=2):
    """Split amount proportionally to weights (largest remainder method)."""
    amount = to_decimal(amount, places)
    ws = _weights(weights)
    unit = unit_for(places)
    total = sum(ws)
    sign = -1 if amount < 0 else 1
    absolute = abs(amount)
    raw = [absolute * w / total for w in ws]
    shares = [r.quantize(unit, rounding=ROUND_DOWN) for r in raw]
    missing = int((absolute - sum(shares)) / unit)
    order = sorted(range(len(ws)), key=lambda i: (-(raw[i] - shares[i]), i))
    for i in order[:missing]:
        shares[i] += unit
    return [s * sign for s in shares]
