"""Retry a callable on failure."""


def retry(func, attempts=3, exceptions=(Exception,)):
    """Call func() until it succeeds or `attempts` calls have failed.

    Only exceptions matching `exceptions` trigger a retry; the last one is re-raised.
    """
    if attempts < 1:
        raise ValueError("attempts must be >= 1")
    last_exc = None
    for _attempt in range(attempts):
        try:
            return func()
        except exceptions as exc:
            last_exc = exc
    raise last_exc


def call_with_fallback(func, fallback, **options):
    """Like retry(), but return fallback instead of raising when all attempts fail."""
    exceptions = options.get("exceptions", (Exception,))
    try:
        return retry(func, **options)
    except exceptions:
        return fallback
