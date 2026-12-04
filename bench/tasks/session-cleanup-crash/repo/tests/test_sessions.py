from auth.sessions import SessionStore


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_create_and_get():
    store = SessionStore(ttl=10, clock=FakeClock())
    sid = store.create("ada")
    assert store.get(sid) == "ada"


def test_get_expired():
    clock = FakeClock()
    store = SessionStore(ttl=10, clock=clock)
    sid = store.create("ada")
    clock.now = 11
    assert store.get(sid) is None


def test_cleanup_nothing_expired():
    store = SessionStore(ttl=10, clock=FakeClock())
    store.create("ada")
    assert store.cleanup() == 0
    assert len(store) == 1
