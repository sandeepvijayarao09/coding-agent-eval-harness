from clock import FakeClock
from keyed import KeyedLimiter
from ratelimit import TokenBucket


def _raises(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError(f"{args} should raise ValueError")


def test_partial_refill():
    clk = FakeClock()
    b = TokenBucket(rate=2, capacity=10, clock=clk)
    assert b.try_acquire(10)
    clk.advance(1.25)
    assert b.available() == 2.5


def test_repeated_queries_do_not_add_tokens():
    clk = FakeClock()
    b = TokenBucket(rate=1, capacity=4, clock=clk)
    assert b.try_acquire(4)
    clk.advance(1)
    assert b.available() == 1.0
    assert b.available() == 1.0
    assert b.wait_time(2) == 1.0
    assert b.available() == 1.0


def test_failed_acquire_consumes_nothing():
    clk = FakeClock()
    b = TokenBucket(rate=1, capacity=4, clock=clk)
    assert b.try_acquire(3)
    assert b.try_acquire(2) is False
    assert b.available() == 1.0
    clk.advance(1)
    assert b.try_acquire(2) is True
    assert b.available() == 0.0


def test_idle_bucket_burst_is_capacity():
    clk = FakeClock()
    b = TokenBucket(rate=10, capacity=3, clock=clk)
    assert b.try_acquire(3)
    clk.advance(60)
    assert [b.try_acquire() for _ in range(5)] == [True, True, True, False, False]


def test_wait_time():
    clk = FakeClock()
    b = TokenBucket(rate=4, capacity=8, clock=clk)
    assert b.wait_time(8) == 0.0
    assert b.try_acquire(8)
    assert b.wait_time(2) == 0.5
    clk.advance(0.25)
    assert b.wait_time(2) == 0.25
    assert b.available() == 1.0


def test_clock_going_backwards_changes_nothing():
    clk = FakeClock(100)
    b = TokenBucket(rate=1, capacity=5, clock=clk)
    assert b.try_acquire(5)
    clk.advance(2)
    assert b.available() == 2.0
    clk.set(50)
    assert b.available() == 2.0
    clk.set(51)
    assert b.available() == 3.0


def test_invalid_n():
    b = TokenBucket(rate=1, capacity=2, clock=FakeClock())
    for n in (0, -1, 3):
        _raises(b.try_acquire, n)
        _raises(b.wait_time, n)


def test_invalid_construction():
    _raises(TokenBucket, 0, 1)
    _raises(TokenBucket, 1, 0)


def test_keyed_limiter_isolates_keys():
    clk = FakeClock()
    lim = KeyedLimiter(rate=1, capacity=2, clock=clk)
    assert lim.allow("a") and lim.allow("a")
    assert lim.allow("a") is False
    assert lim.allow("b") is True
    clk.advance(10)
    assert [lim.allow("a") for _ in range(3)] == [True, True, False]
    assert len(lim) == 2
