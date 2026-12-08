from stock.inventory import Inventory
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
    return clock, inventory, OrderService(inventory)


def test_cancel_after_hold_expired():
    clock, inventory, orders = make()
    order = orders.place("o1", {"mug": 3})
    clock.now = 120
    assert sweep_expired(inventory) == 1
    orders.cancel(order)
    assert inventory.available("mug") == 10


def test_cancel_twice():
    _, inventory, orders = make()
    order = orders.place("o1", {"mug": 3})
    orders.cancel(order)
    orders.cancel(order)
    assert inventory.available("mug") == 10


def test_sweep_after_cancel():
    clock, inventory, orders = make()
    order = orders.place("o1", {"mug": 3})
    orders.cancel(order)
    clock.now = 120
    assert sweep_expired(inventory) == 0
    assert inventory.available("mug") == 10
