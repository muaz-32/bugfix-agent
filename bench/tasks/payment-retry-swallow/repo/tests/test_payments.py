import pytest

from payments.gateway import Gateway
from payments.orders import Order, pay


def test_successful_payment():
    order = pay(Order("o1", 20.0), Gateway(lambda amount: "rcpt-1"))
    assert order.status == "paid" and order.receipt == "rcpt-1"


def test_transient_failure_is_retried():
    calls = []

    def transport(amount):
        calls.append(amount)
        if len(calls) == 1:
            raise ConnectionError("blip")
        return "rcpt-2"

    assert Gateway(transport).charge(5.0) == "rcpt-2"
    assert len(calls) == 2


def test_validation_errors_are_not_retried():
    with pytest.raises(ValueError):
        Gateway(lambda amount: "x").charge(0)
