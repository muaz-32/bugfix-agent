"""Invoices with per-line amounts and tax."""
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal


def to_cents(value) -> float:
    """Round half-up to whole cents (works from the decimal value, not the binary float)."""
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


@dataclass
class Line:
    description: str
    unit_price: float
    quantity: int = 1

    @property
    def amount(self) -> float:
        return to_cents(Decimal(str(self.unit_price)) * self.quantity)


@dataclass
class Invoice:
    tax_rate: float = 0.0
    lines: list[Line] = field(default_factory=list)

    def add(self, description: str, unit_price: float, quantity: int = 1) -> Line:
        line = Line(description, unit_price, quantity)
        self.lines.append(line)
        return line

    @property
    def subtotal(self) -> float:
        return to_cents(sum(Decimal(str(line.amount)) for line in self.lines))

    @property
    def tax(self) -> float:
        return to_cents(Decimal(str(self.subtotal)) * Decimal(str(self.tax_rate)))

    @property
    def total(self) -> float:
        return to_cents(Decimal(str(self.subtotal)) + Decimal(str(self.tax)))
