"""Deterministic clock for tests."""


class FakeClock:
    def __init__(self, start=0.0):
        self.now = float(start)

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds

    def set(self, value):
        self.now = float(value)
