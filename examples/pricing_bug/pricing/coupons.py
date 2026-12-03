"""Coupon codes applied to a cart subtotal."""

COUPONS = {
    "WELCOME10": ("percent", 10),
    "FLAT5": ("fixed", 5.00),
}


class InvalidCoupon(ValueError):
    pass


def apply_coupon(subtotal: float, code: str) -> float:
    try:
        kind, value = COUPONS[code.strip().upper()]
    except KeyError:
        raise InvalidCoupon(f"Unknown coupon: {code}") from None
    if kind == "percent":
        return subtotal * (1 - value / 100)
    return max(0.0, subtotal - value)
