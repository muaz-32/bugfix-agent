"""Cart pricing: bulk discounts per line item, then an optional coupon."""

from __future__ import annotations

from dataclasses import dataclass

from .coupons import apply_coupon

# (minimum quantity, discount rate), largest tier first.
# Pricing page: "10+ units: 5% off, 20+ units: 10% off, 50+ units: 15% off".
BULK_TIERS = [
    (50, 0.15),
    (20, 0.10),
    (10, 0.05),
]


@dataclass
class LineItem:
    sku: str
    unit_price: float
    quantity: int


def bulk_discount_rate(quantity: int) -> float:
    for min_qty, rate in BULK_TIERS:
        if quantity > min_qty:
            return rate
    return 0.0


def line_total(item: LineItem) -> float:
    gross = item.unit_price * item.quantity
    return round(gross * (1 - bulk_discount_rate(item.quantity)), 2)


def cart_total(items: list[LineItem], coupon: str | None = None) -> float:
    subtotal = sum(line_total(item) for item in items)
    if coupon:
        subtotal = apply_coupon(subtotal, coupon)
    return round(subtotal, 2)
