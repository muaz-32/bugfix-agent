"""Order payment flow."""
from dataclasses import dataclass


@dataclass
class Order:
    id: str
    amount: float
    status: str = "pending"
    receipt: str | None = None


def pay(order: Order, gateway) -> Order:
    receipt = gateway.charge(order.amount)
    order.status = "paid"
    order.receipt = receipt
    return order
