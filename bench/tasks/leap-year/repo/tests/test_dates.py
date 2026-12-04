import pytest

from calendar_utils.dates import days_in_month, is_leap


def test_regular_leap_years():
    assert is_leap(2024)
    assert not is_leap(2023)


def test_century_is_not_leap():
    assert not is_leap(1900)


def test_days_in_month():
    assert days_in_month(2024, 2) == 29
    assert days_in_month(2023, 4) == 30


def test_invalid_month():
    with pytest.raises(ValueError):
        days_in_month(2023, 13)
