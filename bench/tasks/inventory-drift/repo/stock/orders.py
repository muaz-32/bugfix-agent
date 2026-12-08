"""Checkout flow on top of the inventory."""
from dataclasses import dataclass, field

from .inventory import Inventory, OutOfStock


@dataclass
class Order:
    id: str
    lines: dict[str, int]
    reservation_ids: list[int] = field(default_factory=list)
    status: str = "open"


class OrderService:
    def __init__(self, inventory: Inventory):
        self.inventory = inventory

    def place(self, order_id: str, lines: dict[str, int]) -> Order:
        order = Order(order_id, dict(lines))
        try:
            for sku, qty in lines.items():
                order.reservation_ids.append(self.inventory.reserve(sku, qty).id)
        except OutOfStock:
            for rid in order.reservation_ids:
                self.inventory.release(rid)
            raise
        return order

    def pay(self, order: Order) -> None:
        for rid in order.reservation_ids:
            self.inventory.commit(rid)
        order.status = "paid"

    def cancel(self, order: Order) -> None:
        for rid in order.reservation_ids:
            self.inventory.release(rid)
        order.status = "cancelled"
