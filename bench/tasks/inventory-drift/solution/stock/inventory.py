"""Stock levels and short-lived reservations ("holds") taken at checkout."""
from __future__ import annotations

import itertools
from dataclasses import dataclass


class OutOfStock(Exception):
    pass


class UnknownReservation(KeyError):
    pass


@dataclass
class Reservation:
    id: int
    sku: str
    qty: int
    expires_at: float
    state: str = "held"  # held -> committed (paid) | released (cancelled) | expired (timed out)


class Inventory:
    def __init__(self, clock, hold_seconds: float = 900):
        self.clock = clock
        self.hold_seconds = hold_seconds
        self._on_hand: dict[str, int] = {}
        self._reservations: dict[int, Reservation] = {}
        self._ids = itertools.count(1)

    def receive(self, sku: str, qty: int) -> None:
        if qty <= 0:
            raise ValueError("qty must be positive")
        self._on_hand[sku] = self._on_hand.get(sku, 0) + qty

    def available(self, sku: str) -> int:
        return self._on_hand.get(sku, 0)

    def reserve(self, sku: str, qty: int) -> Reservation:
        if qty <= 0:
            raise ValueError("qty must be positive")
        if self.available(sku) < qty:
            raise OutOfStock(sku)
        self._on_hand[sku] -= qty
        reservation = Reservation(next(self._ids), sku, qty, self.clock() + self.hold_seconds)
        self._reservations[reservation.id] = reservation
        return reservation

    def get(self, reservation_id: int) -> Reservation:
        try:
            return self._reservations[reservation_id]
        except KeyError:
            raise UnknownReservation(reservation_id) from None

    def commit(self, reservation_id: int) -> None:
        """The order was paid: the held stock is sold."""
        reservation = self.get(reservation_id)
        if reservation.state != "held":
            raise ValueError(f"reservation {reservation_id} is {reservation.state}")
        reservation.state = "committed"

    def release(self, reservation_id: int) -> None:
        """The order was cancelled: give the held stock back."""
        reservation = self.get(reservation_id)
        if reservation.state == "committed":
            raise ValueError(f"reservation {reservation_id} was already paid for")
        if reservation.state != "held":
            return  # already released or expired: its stock went back then
        self._on_hand[reservation.sku] += reservation.qty
        reservation.state = "released"

    def expire(self, reservation: Reservation) -> None:
        """Called by the sweeper when a hold times out."""
        self._on_hand[reservation.sku] += reservation.qty
        reservation.state = "expired"

    def reservations(self) -> list[Reservation]:
        return list(self._reservations.values())
