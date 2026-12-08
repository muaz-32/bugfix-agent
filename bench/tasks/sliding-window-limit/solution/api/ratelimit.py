"""Per-client request rate limiting."""
import time
from collections import defaultdict, deque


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
        self._log: dict[str, deque] = defaultdict(deque)

    def _now(self, now):
        return self.clock() if now is None else now

    def _recent(self, key: str, now: float) -> deque:
        log = self._log[key]
        while log and log[0] + self.window <= now:
            log.popleft()
        return log

    def allow(self, key: str, now: float | None = None) -> bool:
        now = self._now(now)
        log = self._recent(key, now)
        if len(log) >= self.limit:
            return False
        log.append(now)
        return True

    def remaining(self, key: str, now: float | None = None) -> int:
        return self.limit - len(self._recent(key, self._now(now)))

    def retry_after(self, key: str, now: float | None = None) -> float:
        """Seconds until `key` may make another request (0 if it may now)."""
        now = self._now(now)
        log = self._recent(key, now)
        if len(log) < self.limit:
            return 0.0
        return log[0] + self.window - now
