"""Account balances, computed by replaying events."""


def replay(events, start: int = 0) -> int:
    return start + sum(e.delta() for e in events)


def balance(store, snapshot=None) -> int:
    if snapshot is None:
        return replay(store.all())
    return replay(store.since(snapshot.seq), snapshot.balance)
