"""Fast lookups in sorted data."""


def find(items: list, target) -> int:
    """Index of target in the sorted list `items`, or -1."""
    lo, hi = 0, len(items) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if items[mid] == target:
            return mid
        if items[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1


def contains(items: list, target) -> bool:
    return find(items, target) != -1


class PriceTable:
    def __init__(self, rows):
        rows = sorted(rows)
        self._skus = [sku for sku, _ in rows]
        self._prices = [price for _, price in rows]

    def price_for(self, sku: str) -> float:
        i = find(self._skus, sku)
        if i == -1:
            raise KeyError(f"unknown SKU: {sku}")
        return self._prices[i]
