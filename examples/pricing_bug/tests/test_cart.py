import pytest

from pricing.cart import LineItem, bulk_discount_rate, cart_total
from pricing.coupons import InvalidCoupon


def test_no_discount_for_small_orders():
    assert cart_total([LineItem("pen", 2.00, 3)]) == 6.00


def test_twenty_five_units_get_ten_percent():
    assert cart_total([LineItem("pen", 2.00, 25)]) == 45.00


@pytest.mark.parametrize("qty, rate", [(9, 0.0), (10, 0.05), (20, 0.10), (50, 0.15)])
def test_bulk_tiers_start_at_their_minimum(qty, rate):
    assert bulk_discount_rate(qty) == rate


def test_coupon_applies_after_bulk_discount():
    assert cart_total([LineItem("pen", 2.00, 25)], coupon="welcome10") == 40.50


def test_unknown_coupon_raises():
    with pytest.raises(InvalidCoupon):
        cart_total([LineItem("pen", 2.00, 1)], coupon="NOPE")
