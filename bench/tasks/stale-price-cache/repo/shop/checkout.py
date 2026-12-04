"""Shopping cart totals."""


class Cart:
    def __init__(self, catalog):
        self.catalog = catalog
        self.lines: dict[str, int] = {}

    def add(self, sku: str, quantity: int = 1) -> None:
        self.lines[sku] = self.lines.get(sku, 0) + quantity

    def total(self) -> float:
        return round(sum(self.catalog.price(sku) * qty for sku, qty in self.lines.items()), 2)
