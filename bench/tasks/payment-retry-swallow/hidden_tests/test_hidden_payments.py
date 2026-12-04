import pytest

from payments.gateway import Gateway
from payments.orders import Order, pay


def always_down():
    calls = []

    def transport(amount):
        calls.append(amount)
        raise ConnectionError("provider down")

    return transport, calls


def test_charge_raises_after_last_attempt():
    transport, calls = always_down()
    with pytest.raises(ConnectionError):
        Gateway(transport).charge(10.0)
    assert len(calls) == 3


def test_order_stays_pending():
    transport, _ = always_down()
    order = Order("o2", 10.0)
    with pytest.raises(ConnectionError):
        pay(order, Gateway(transport))
    assert order.status == "pending" and order.receipt is None
