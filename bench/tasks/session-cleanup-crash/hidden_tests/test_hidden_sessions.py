from auth.sessions import SessionStore


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_cleanup_removes_expired():
    clock = FakeClock()
    store = SessionStore(ttl=10, clock=clock)
    store.create("old1")
    store.create("old2")
    clock.now = 8
    live = store.create("new")
    clock.now = 15
    assert store.cleanup() == 2
    assert len(store) == 1
    assert store.get(live) == "new"
