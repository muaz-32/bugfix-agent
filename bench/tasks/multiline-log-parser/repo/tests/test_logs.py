from datetime import datetime, timedelta, timezone

from logs.parser import Entry, parse, parse_line
from logs.stats import count_by_level, errors_by_logger, time_range


def test_parse_line():
    e = parse_line("2026-03-01T10:00:00+06:00 INFO app.web: started")
    assert e.level == "INFO" and e.logger == "app.web" and e.message == "started"
    assert e.timestamp == datetime(2026, 3, 1, 10, tzinfo=timezone(timedelta(hours=6)))


def test_fractional_seconds():
    assert parse_line("2026-03-01T10:00:00.250+00:00 DEBUG a: x").timestamp.microsecond == 250000


def test_garbage_line():
    assert parse(["garbage"]) == [Entry(None, "UNKNOWN", "", "garbage")]


def test_stats():
    entries = parse([
        "2026-03-01T10:00:00+00:00 INFO app.web: started",
        "2026-03-01T10:00:05+00:00 ERROR app.db: query failed",
        "",
        "2026-03-01T10:00:09+00:00 ERROR app.db: query failed again",
    ])
    assert count_by_level(entries) == {"INFO": 1, "ERROR": 2}
    assert errors_by_logger(entries) == {"app.db": 2}
    assert time_range(entries)[1].second == 9
