from calendar_utils.dates import days_in_month, days_in_year, is_leap


def test_divisible_by_400():
    assert is_leap(2000)
    assert days_in_month(2000, 2) == 29
    assert days_in_year(2400) == 366


def test_other_centuries_still_not_leap():
    assert not is_leap(2100)
