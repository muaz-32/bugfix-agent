"""In-memory login sessions with a time-to-live."""
import itertools
import time


class SessionStore:
    def __init__(self, ttl: float = 3600, clock=time.monotonic):
        self.ttl = ttl
        self.clock = clock
        self._sessions = {}
        self._ids = itertools.count(1)

    def create(self, user: str) -> str:
        sid = f"s{next(self._ids)}"
        self._sessions[sid] = (user, self.clock())
        return sid

    def _expired(self, created: float) -> bool:
        return self.clock() - created > self.ttl

    def get(self, sid: str):
        entry = self._sessions.get(sid)
        if entry is None:
            return None
        user, created = entry
        if self._expired(created):
            del self._sessions[sid]
            return None
        return user

    def cleanup(self) -> int:
        removed = 0
        for sid, (user, created) in list(self._sessions.items()):
            if self._expired(created):
                del self._sessions[sid]
                removed += 1
        return removed

    def __len__(self) -> int:
        return len(self._sessions)
