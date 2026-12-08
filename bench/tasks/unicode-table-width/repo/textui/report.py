"""The `report` command: a table of customers and their spend."""
from .table import render


def money(cents: int) -> str:
    return f"{cents / 100:,.2f}"


def customer_report(customers) -> str:
    rows = [[c["name"], c["city"], money(c["spend"])] for c in customers]
    return render(["Name", "City", "Spend"], rows, align={"Spend": "right"})
