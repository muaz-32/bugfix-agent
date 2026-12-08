import pytest

from api.middleware import Response, handle
from api.ratelimit import RateLimiter


def ok():
    return Response(200, body="ok")


def test_limit_within_a_burst():
    limiter = RateLimiter(5, 60)
    assert [limiter.allow("a", t) for t in range(6)] == [True] * 5 + [False]


def test_keys_are_independent():
    limiter = RateLimiter(1, 60)
    assert limiter.allow("a", 0) and limiter.allow("b", 0)


def test_allowed_again_much_later():
    limiter = RateLimiter(2, 60)
    limiter.allow("a", 0)
    limiter.allow("a", 1)
    assert limiter.allow("a", 100)


def test_remaining():
    limiter = RateLimiter(3, 60)
    limiter.allow("a", 0)
    assert limiter.remaining("a", 0) == 2


def test_middleware_429():
    limiter = RateLimiter(5, 60)
    for t in range(5):
        assert handle("1.2.3.4", limiter, ok, now=t).status == 200
    resp = handle("1.2.3.4", limiter, ok, now=5)
    assert resp.status == 429 and resp.headers["Retry-After"] == "55"


def test_bad_config():
    with pytest.raises(ValueError):
        RateLimiter(0, 60)
