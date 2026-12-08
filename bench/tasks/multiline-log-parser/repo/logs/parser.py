"""Parse application logs: `<ISO timestamp> <LEVEL> <logger>: <message>`."""
import re
from dataclasses import dataclass
from datetime import datetime

LINE = re.compile(
    r"^(?P<ts>\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:[+-]\d\d:\d\d)?) "
    r"(?P<level>[A-Z]+) (?P<logger>[\w.]+): (?P<message>.*)$"
)


@dataclass
class Entry:
    timestamp: datetime | None
    level: str
    logger: str
    message: str


def parse_line(line: str) -> Entry | None:
    m = LINE.match(line)
    if not m:
        return None
    return Entry(datetime.fromisoformat(m["ts"]), m["level"], m["logger"], m["message"])


def parse(lines) -> list[Entry]:
    entries = []
    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip():
            continue
        entry = parse_line(line)
        entries.append(entry if entry else Entry(None, "UNKNOWN", "", line))
    return entries
