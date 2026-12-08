"""Numbers for the error dashboard."""
from collections import Counter


def count_by_level(entries) -> dict[str, int]:
    return dict(Counter(e.level for e in entries))


def errors_by_logger(entries) -> dict[str, int]:
    return dict(Counter(e.logger for e in entries if e.level in ("ERROR", "CRITICAL")))


def time_range(entries):
    stamps = [e.timestamp for e in entries if e.timestamp is not None]
    return (min(stamps), max(stamps)) if stamps else None
