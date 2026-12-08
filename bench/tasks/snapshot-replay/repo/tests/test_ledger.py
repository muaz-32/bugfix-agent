import pytest

from ledger.account import balance
from ledger.events import EventStore
from ledger.snapshots import take_snapshot
from ledger.statement import statement_lines


def test_full_replay():
    store = EventStore()
    store.append("deposit", 10000)
    store.append("withdrawal", 2500)
    store.append("fee", 100)
    assert balance(store) == 7400


def test_snapshot_of_empty_account():
    store = EventStore()
    snap = take_snapshot(store, balance)
    store.append("deposit", 500)
    assert balance(store, snap) == 500


def test_first_statement():
    store = EventStore()
    store.append("deposit", 1050)
    store.append("fee", 50)
    assert statement_lines(store, 0) == ["#1 deposit    +10.50", "#2 fee        -0.50"]


def test_validation():
    with pytest.raises(ValueError):
        EventStore().append("gift", 5)
