"""Per-client request rate limiting."""
import time
from collections import defaultdict


class RateLimiter:
    """Allow at most `limit` requests per key in any `window`-second period.

    A request made at time t counts against its key until t + window.
    """

    def __init__(self, limit: int, window: float, clock=time.monotonic):
        if limit < 1 or window <= 0:
            raise ValueError("limit must be >= 1 and window > 0")
        self.limit = limit
        self.window = window
        self.clock = clock
        self._counts: dict[tuple[str, int], int] = defaultdict(int)

    def _now(self, now):
        return self.clock() if now is None else now

    def _bucket(self, now: float) -> int:
        return int(now // self.window)

    def allow(self, key: str, now: float | None = None) -> bool:
        now = self._now(now)
        slot = (key, self._bucket(now))
        if self._counts[slot] >= self.limit:
            return False
        self._counts[slot] += 1
        return True

    def remaining(self, key: str, now: float | None = None) -> int:
        now = self._now(now)
        return self.limit - self._counts[(key, self._bucket(now))]

    def retry_after(self, key: str, now: float | None = None) -> float:
        """Seconds until `key` may make another request (0 if it may now)."""
        now = self._now(now)
        if self.remaining(key, now) > 0:
            return 0.0
        return (self._bucket(now) + 1) * self.window - now
