"""Periodic snapshots, so balances don't need a full replay."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Snapshot:
    balance: int
    seq: int  # the last event included in `balance`


def take_snapshot(store, balance_fn) -> Snapshot:
    return Snapshot(balance_fn(store), store.last_seq)
