"""Product prices, with a read cache in front of the (slow) store."""


class Catalog:
    def __init__(self, store):
        self._store = store
        self._cache: dict[str, float] = {}

    def price(self, sku: str) -> float:
        if sku not in self._cache:
            self._cache[sku] = self._store.load_price(sku)
        return self._cache[sku]

    def set_price(self, sku: str, price: float) -> None:
        if price < 0:
            raise ValueError("price can't be negative")
        self._store.save_price(sku, price)
        self._cache.pop(sku, None)

    def remove(self, sku: str) -> None:
        self._store.delete(sku)
        self._cache.pop(sku, None)
