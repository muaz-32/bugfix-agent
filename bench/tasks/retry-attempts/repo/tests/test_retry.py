import pytest

from netutil.retry import RetryError, retry


def test_first_try():
    assert retry(lambda: 42) == 42


def test_succeeds_on_second_try():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 2:
            raise IOError("boom")
        return "ok"

    assert retry(flaky, attempts=3) == "ok"


def test_gives_up():
    def always_fails():
        raise IOError("down")

    with pytest.raises(RetryError):
        retry(always_fails, attempts=3)
