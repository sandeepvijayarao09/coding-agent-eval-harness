"""Retry a callable on failure."""
import random
import time


def _delay(k, base_delay, factor, max_delay, jitter, rng):
    delay = base_delay * factor ** (k - 1)
    if max_delay is not None:
        delay = min(delay, max_delay)
    if jitter > 0:
        delay = delay * (1 - jitter * rng.random())
    return delay


def retry(func, attempts=3, exceptions=(Exception,), base_delay=0.0, factor=2.0,
          max_delay=None, jitter=0.0, sleep=time.sleep, rng=None):
    """Call func() until it succeeds or `attempts` calls have failed.

    Only exceptions matching `exceptions` trigger a retry; the last one is re-raised.
    Before retry k, sleep(min(base_delay * factor ** (k - 1), max_delay)) scaled by jitter.
    """
    if attempts < 1:
        raise ValueError("attempts must be >= 1")
    if base_delay < 0:
        raise ValueError("base_delay must be >= 0")
    if factor < 1:
        raise ValueError("factor must be >= 1")
    if max_delay is not None and max_delay < 0:
        raise ValueError("max_delay must be >= 0")
    if not 0 <= jitter <= 1:
        raise ValueError("jitter must be in [0, 1]")
    if rng is None:
        rng = random
    last_exc = None
    for attempt in range(attempts):
        if attempt:
            sleep(_delay(attempt, base_delay, factor, max_delay, jitter, rng))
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
