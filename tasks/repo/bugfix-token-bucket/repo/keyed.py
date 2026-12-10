"""One token bucket per key (e.g. per client IP)."""
import time

from ratelimit import TokenBucket


class KeyedLimiter:
    def __init__(self, rate, capacity, clock=time.monotonic):
        self.rate = rate
        self.capacity = capacity
        self._clock = clock
        self._buckets = {}

    def bucket(self, key):
        b = self._buckets.get(key)
        if b is None:
            b = self._buckets[key] = TokenBucket(self.rate, self.capacity, self._clock)
        return b

    def allow(self, key, n=1):
        return self.bucket(key).try_acquire(n)

    def __len__(self):
        return len(self._buckets)
