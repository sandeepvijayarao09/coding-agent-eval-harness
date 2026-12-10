"""Input validation shared by the money helpers."""
from decimal import Decimal


def unit_for(places):
    """Smallest representable unit for the given number of decimal places."""
    if not isinstance(places, int) or places < 0:
        raise ValueError("places must be a non-negative int")
    return Decimal(1).scaleb(-places)


def to_decimal(value, places):
    """Convert value to a Decimal quantized to `places`, refusing lossy input."""
    if isinstance(value, (float, bool)):
        raise TypeError("use str, int or Decimal for money, not %s" % type(value).__name__)
    if isinstance(value, (int, str)):
        value = Decimal(value)
    elif not isinstance(value, Decimal):
        raise TypeError("unsupported amount type %s" % type(value).__name__)
    unit = unit_for(places)
    quantized = value.quantize(unit)
    if quantized != value:
        raise ValueError(f"{value} has more than {places} decimal places")
    return quantized
