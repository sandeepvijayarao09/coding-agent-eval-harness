from clock import FakeClock
from ratelimit import TokenBucket


def test_tokens_capped_at_capacity():
    clk = FakeClock()
    b = TokenBucket(rate=1, capacity=5, clock=clk)
    clk.advance(100)
    assert b.available() == 5.0


def test_starts_full():
    b = TokenBucket(rate=2, capacity=3, clock=FakeClock())
    assert b.try_acquire(3) is True
    assert b.try_acquire() is False
