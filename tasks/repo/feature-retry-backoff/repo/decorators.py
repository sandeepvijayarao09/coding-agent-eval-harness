"""Decorator form of retry()."""
import functools

from retry import retry


def retrying(**options):
    """@retrying(attempts=5) wraps a function so every call is retried."""

    def decorate(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            return retry(lambda: fn(*args, **kwargs), **options)

        return wrapper

    return decorate
