"""Persistent product storage (in memory here, a database in production)."""


class UnknownProduct(KeyError):
    pass


class MemoryStore:
    def __init__(self, prices=None):
        self._prices = dict(prices or {})
        self.reads = 0

    def load_price(self, sku: str) -> float:
        self.reads += 1
        try:
            return self._prices[sku]
        except KeyError:
            raise UnknownProduct(sku) from None

    def save_price(self, sku: str, price: float) -> None:
        self._prices[sku] = price

    def delete(self, sku: str) -> None:
        self._prices.pop(sku, None)
