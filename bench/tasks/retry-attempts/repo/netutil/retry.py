"""Retry flaky calls."""
import time


class RetryError(Exception):
    pass


def retry(fn, attempts: int = 3, delay: float = 0.0, exceptions=(Exception,)):
    """Call fn() up to `attempts` times; return its first successful result."""
    last = None
    for attempt in range(1, attempts):
        try:
            return fn()
        except exceptions as e:
            last = e
            if delay:
                time.sleep(delay)
    raise RetryError(f"gave up after {attempts} attempts") from last
