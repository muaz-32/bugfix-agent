from timefmt.durations import format_duration, split_duration


def test_hours():
    assert format_duration(3661) == "1h 1m 1s"
    assert format_duration(3600) == "1h"
    assert format_duration(7322) == "2h 2m 2s"


def test_split():
    assert split_duration(5400) == (1, 30, 0)
