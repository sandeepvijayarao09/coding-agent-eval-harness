"""Deterministic clock for tests and simulations."""


class FakeClock:
    """A callable clock that only moves when told to."""

    def __init__(self, start=0.0):
        self.now = float(start)

    def __call__(self):
        return self.now

    def advance(self, seconds):
        if seconds < 0:
            raise ValueError("clock cannot go backwards")
        self.now += seconds
