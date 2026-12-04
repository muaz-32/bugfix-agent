"""Retry decorator for calls to flaky services."""
import functools
import time


def retrying(attempts: int = 3, delay: float = 0.0, on=(ConnectionError, TimeoutError)):
    def decorate(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(attempts):
                try:
                    return fn(*args, **kwargs)
                except on:
                    if attempt == attempts - 1:
                        raise
                    if delay:
                        time.sleep(delay)
        return wrapper
    return decorate
