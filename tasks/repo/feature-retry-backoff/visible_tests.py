from retry import retry


def test_exponential_backoff_sleeps():
    sleeps = []

    def always_fail():
        raise RuntimeError("down")

    try:
        retry(always_fail, attempts=4, base_delay=1.0, sleep=sleeps.append)
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected RuntimeError")
    assert sleeps == [1.0, 2.0, 4.0]
