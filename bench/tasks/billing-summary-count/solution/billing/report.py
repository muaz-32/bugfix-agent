"""Summaries of invoice exports ("customer,amount" lines)."""
from dataclasses import dataclass


@dataclass
class Row:
    customer: str
    amount: float


def parse(lines):
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        customer, amount = line.split(",")
        yield Row(customer.strip(), float(amount))


def summary(lines) -> dict:
    rows = list(parse(lines))
    total = sum(r.amount for r in rows)
    count = sum(1 for _ in rows)
    average = round(total / count, 2) if count else 0.0
    return {"total": round(total, 2), "count": count, "average": average}


def top_customer(lines):
    totals: dict[str, float] = {}
    for row in parse(lines):
        totals[row.customer] = totals.get(row.customer, 0) + row.amount
    return max(totals, key=totals.get) if totals else None
