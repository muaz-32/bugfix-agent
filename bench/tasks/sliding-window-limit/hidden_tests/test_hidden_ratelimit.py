from api.middleware import Response, handle
from api.ratelimit import RateLimiter


def ok():
    return Response(200, body="ok")


def test_no_double_burst_across_boundary():
    limiter = RateLimiter(5, 60)
    assert all(limiter.allow("a", 59) for _ in range(5))
    assert not limiter.allow("a", 61)
    assert limiter.remaining("a", 61) == 0


def test_window_slides():
    limiter = RateLimiter(2, 60)
    assert limiter.allow("a", 10) and limiter.allow("a", 40)
    assert not limiter.allow("a", 69)
    assert limiter.allow("a", 70)        # the request at 10 no longer counts
    assert not limiter.allow("a", 71)
    assert limiter.remaining("a", 100) == 1


def test_retry_after_is_accurate():
    limiter = RateLimiter(5, 60)
    for _ in range(5):
        limiter.allow("a", 59)
    assert limiter.retry_after("a", 61) == 58
    assert limiter.retry_after("a", 119) == 0
    assert limiter.allow("a", 119)


def test_middleware_header():
    limiter = RateLimiter(5, 60)
    for _ in range(5):
        handle("ip", limiter, ok, now=59)
    resp = handle("ip", limiter, ok, now=61)
    assert resp.status == 429 and resp.headers["Retry-After"] == "58"
