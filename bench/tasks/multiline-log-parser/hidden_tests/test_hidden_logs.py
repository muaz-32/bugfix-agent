from datetime import datetime, timezone

from logs.parser import parse, parse_line
from logs.stats import count_by_level, errors_by_logger, time_range

LOG = """2026-03-01T10:00:00+00:00 INFO app.web: started
2026-03-01T10:00:05+00:00 ERROR app.db: query failed
Traceback (most recent call last):
  File "db.py", line 10, in run
    cursor.execute(sql)
psycopg.OperationalError: connection lost
2026-03-01T10:00:06Z WARNING app.web: slow request
"""


def lines():
    # Remove the indentation this test file adds, keeping the traceback's own.
    return [line[4:] if line.startswith("    ") else line for line in LOG.splitlines()]


def test_traceback_stays_with_its_entry():
    entries = parse(lines())
    assert [e.level for e in entries] == ["INFO", "ERROR", "WARNING"]
    message = entries[1].message
    assert message.startswith("query failed")
    assert "Traceback (most recent call last):" in message
    assert message.endswith("connection lost")


def test_utc_z_timestamps():
    entry = parse_line("2026-03-01T10:00:06Z INFO app.web: hi")
    assert entry is not None and entry.level == "INFO"
    assert entry.timestamp == datetime(2026, 3, 1, 10, 0, 6, tzinfo=timezone.utc)


def test_dashboard_numbers():
    entries = parse(lines())
    assert count_by_level(entries) == {"INFO": 1, "ERROR": 1, "WARNING": 1}
    assert errors_by_logger(entries) == {"app.db": 1}
    start, end = time_range(entries)
    assert (end - start).total_seconds() == 6
