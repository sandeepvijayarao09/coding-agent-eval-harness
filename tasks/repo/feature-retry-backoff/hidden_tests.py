import random

from decorators import retrying
from retry import call_with_fallback, retry


class Flaky:
    def __init__(self, failures, exc=ConnectionError):
        self.failures = failures
        self.exc = exc
        self.calls = 0

    def __call__(self):
        self.calls += 1
        if self.calls <= self.failures:
            raise self.exc(f"fail {self.calls}")
        return "ok"


def _raises(exc, fn):
    try:
        fn()
    except exc as e:
        return e
    raise AssertionError(f"expected {exc.__name__}")


def test_success_after_failures_sleeps_only_between():
    sleeps = []
    f = Flaky(2)
    assert retry(f, attempts=5, base_delay=0.5, factor=3, sleep=sleeps.append) == "ok"
    assert f.calls == 3
    assert sleeps == [0.5, 1.5]


def test_max_delay_caps():
    sleeps = []
    _raises(ConnectionError, lambda: retry(Flaky(10), attempts=6, base_delay=1, max_delay=5, sleep=sleeps.append))
    assert sleeps == [1, 2, 4, 5, 5]


def test_seeded_jitter_matches_formula():
    sleeps = []
    _raises(ConnectionError, lambda: retry(Flaky(10), attempts=4, base_delay=2.0, max_delay=6.0, jitter=0.5,
                                           sleep=sleeps.append, rng=random.Random(1234)))
    ref = random.Random(1234)
    expected = [min(2.0 * 2.0 ** (k - 1), 6.0) * (1 - 0.5 * ref.random()) for k in (1, 2, 3)]
    assert len(sleeps) == len(expected) == 3
    assert all(abs(a - b) < 1e-12 for a, b in zip(sleeps, expected)), (sleeps, expected)


def test_rng_untouched_without_jitter():
    class Boom:
        def random(self):
            raise AssertionError("rng used without jitter")

    sleeps = []
    assert retry(Flaky(1), attempts=2, base_delay=1, sleep=sleeps.append, rng=Boom()) == "ok"
    assert sleeps == [1]


def test_default_delay_zero_still_calls_sleep():
    sleeps = []
    assert retry(Flaky(2), attempts=3, sleep=sleeps.append) == "ok"
    assert sleeps == [0.0, 0.0]


def test_non_matching_exception_propagates_immediately():
    sleeps = []
    f = Flaky(5, exc=KeyError)
    _raises(KeyError, lambda: retry(f, attempts=5, exceptions=(ConnectionError,), base_delay=1, sleep=sleeps.append))
    assert f.calls == 1 and sleeps == []


def test_last_exception_reraised():
    e = _raises(ConnectionError, lambda: retry(Flaky(9), attempts=3, sleep=lambda d: None))
    assert str(e) == "fail 3"


def test_argument_validation_before_calling():
    f = Flaky(0)
    for kwargs in ({"attempts": 0}, {"jitter": 1.5}, {"jitter": -0.1}, {"base_delay": -1},
                   {"factor": 0.5}, {"max_delay": -1}):
        _raises(ValueError, lambda: retry(f, sleep=lambda d: None, **kwargs))
    assert f.calls == 0


def test_decorator_and_fallback_forward_options():
    sleeps = []
    state = Flaky(2)

    @retrying(attempts=3, base_delay=0.25, sleep=sleeps.append)
    def fetch():
        return state()

    assert fetch() == "ok"
    assert sleeps == [0.25, 0.5]
    slept = []
    assert call_with_fallback(Flaky(9), "fb", attempts=2, base_delay=3, sleep=slept.append) == "fb"
    assert slept == [3]
