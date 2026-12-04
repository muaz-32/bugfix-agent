"""Memoize a one-argument function with an LRU cache."""
import functools

from .lru import LRUCache

_MISSING = object()


def memoize(capacity: int = 128):
    def decorate(fn):
        cache = LRUCache(capacity)

        @functools.wraps(fn)
        def wrapper(arg):
            value = cache.get(arg, _MISSING)
            if value is _MISSING:
                value = fn(arg)
                cache.put(arg, value)
            return value

        wrapper.cache = cache
        return wrapper
    return decorate
