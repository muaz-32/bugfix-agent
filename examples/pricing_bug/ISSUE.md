# Bulk discount not applied at exactly 10 units

A customer ordered exactly 10 notebooks and was charged full price. Our pricing
page says "10+ units: 5% off", and ordering 11 does get the discount.

CI is also red since we added a test for the tier boundaries
(`tests/test_cart.py::test_bulk_tiers_start_at_their_minimum`).
