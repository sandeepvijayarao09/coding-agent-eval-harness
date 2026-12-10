"""A small LRU cache whose entries also expire after a fixed TTL."""
import time
from collections import OrderedDict


class TTLCache:
    def __init__(self, capacity, ttl, clock=time.monotonic):
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        if ttl <= 0:
            raise ValueError("ttl must be > 0")
        self.capacity = capacity
        self.ttl = ttl
        self._clock = clock
        self._data = OrderedDict()  # key -> (value, stored_at); oldest first

    def _expired(self, stored_at, now):
        return now - stored_at >= self.ttl

    def _purge(self, now):
        stale = [k for k, (_, t) in self._data.items() if self._expired(t, now)]
        for k in stale:
            del self._data[k]

    def get(self, key, default=None):
        now = self._clock()
        item = self._data.get(key)
        if item is None:
            return default
        value, stored_at = item
        if self._expired(stored_at, now):
            del self._data[key]
            return default
        self._data.move_to_end(key)
        return value

    def set(self, key, value):
        now = self._clock()
        if key not in self._data and len(self._data) >= self.capacity:
            self._purge(now)
            if len(self._data) >= self.capacity:
                self._data.popitem(last=False)
        self._data[key] = (value, now)
        self._data.move_to_end(key)

    def __contains__(self, key):
        item = self._data.get(key)
        return item is not None and not self._expired(item[1], self._clock())

    def __len__(self):
        self._purge(self._clock())
        return len(self._data)

    def keys(self):
        """Live keys from least to most recently used."""
        now = self._clock()
        return [k for k, (_, t) in self._data.items() if not self._expired(t, now)]
