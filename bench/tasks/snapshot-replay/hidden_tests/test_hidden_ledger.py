from ledger.account import balance
from ledger.events import EventStore
from ledger.snapshots import take_snapshot
from ledger.statement import statement_lines


def store_with(*events):
    store = EventStore()
    for kind, amount in events:
        store.append(kind, amount)
    return store


def test_snapshot_then_more_events():
    store = store_with(("deposit", 10000), ("withdrawal", 2500), ("fee", 100))
    snap = take_snapshot(store, balance)
    store.append("deposit", 500)
    store.append("withdrawal", 1000)
    assert balance(store, snap) == balance(store) == 6900


def test_snapshot_with_nothing_new():
    store = store_with(("deposit", 10000), ("withdrawal", 2500))
    snap = take_snapshot(store, balance)
    assert balance(store, snap) == 7500


def test_next_statement_starts_after_previous():
    store = store_with(("deposit", 1000), ("fee", 50), ("deposit", 200))
    assert [line.split()[0] for line in statement_lines(store, 2)] == ["#3"]
    assert statement_lines(store, 3) == []
