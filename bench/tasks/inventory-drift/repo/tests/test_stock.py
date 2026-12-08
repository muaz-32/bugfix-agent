import pytest

from stock.inventory import Inventory, OutOfStock
from stock.orders import OrderService
from stock.sweeper import sweep_expired


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def make():
    clock = Clock()
    inventory = Inventory(clock, hold_seconds=60)
    inventory.receive("mug", 10)
    inventory.receive("cap", 2)
    return clock, inventory, OrderService(inventory)


def test_reserve_and_pay():
    _, inventory, orders = make()
    order = orders.place("o1", {"mug": 3})
    orders.pay(order)
    assert inventory.available("mug") == 7


def test_cancel_returns_stock():
    _, inventory, orders = make()
    order = orders.place("o1", {"mug": 3})
    orders.cancel(order)
    assert inventory.available("mug") == 10


def test_out_of_stock_rolls_back():
    _, inventory, orders = make()
    with pytest.raises(OutOfStock):
        orders.place("o1", {"mug": 3, "cap": 5})
    assert inventory.available("mug") == 10


def test_sweeper_returns_abandoned_stock():
    clock, inventory, orders = make()
    orders.place("o1", {"mug": 4})
    clock.now = 61
    assert sweep_expired(inventory) == 1
    assert inventory.available("mug") == 10


def test_paid_orders_cannot_be_released():
    _, inventory, orders = make()
    order = orders.place("o1", {"mug": 1})
    orders.pay(order)
    with pytest.raises(ValueError):
        inventory.release(order.reservation_ids[0])
