import pytest

from netutil.retry import RetryError, retry


def make_flaky(failures):
    calls = []

    def fn():
        calls.append(1)
        if len(calls) <= failures:
            raise IOError("boom")
        return "ok"

    return fn, calls


def test_succeeds_on_last_attempt():
    fn, calls = make_flaky(2)
    assert retry(fn, attempts=3) == "ok"
    assert len(calls) == 3


def test_tries_exactly_attempts_times():
    fn, calls = make_flaky(100)
    with pytest.raises(RetryError):
        retry(fn, attempts=4)
    assert len(calls) == 4


def test_single_attempt_still_calls():
    fn, calls = make_flaky(0)
    assert retry(fn, attempts=1) == "ok"
    assert len(calls) == 1
