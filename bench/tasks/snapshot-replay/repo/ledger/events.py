"""Append-only log of account events. Amounts are in cents."""
from dataclasses import dataclass

KINDS = ("deposit", "withdrawal", "fee")


@dataclass(frozen=True)
class Event:
    seq: int
    kind: str
    amount: int

    def delta(self) -> int:
        return self.amount if self.kind == "deposit" else -self.amount


class EventStore:
    def __init__(self):
        self._events: list[Event] = []

    def append(self, kind: str, amount: int) -> Event:
        if kind not in KINDS:
            raise ValueError(f"unknown event kind: {kind}")
        if amount <= 0:
            raise ValueError("amount must be positive")
        event = Event(len(self._events) + 1, kind, amount)
        self._events.append(event)
        return event

    def all(self) -> list[Event]:
        return list(self._events)

    def since(self, seq: int) -> list[Event]:
        """Events recorded after event number `seq`."""
        return [e for e in self._events if e.seq >= seq]

    @property
    def last_seq(self) -> int:
        return self._events[-1].seq if self._events else 0
