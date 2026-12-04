"""Plain-text rendering of invoices."""


def render(invoice) -> str:
    rows = [f"{line.description:<20}{line.quantity:>4} x {line.unit_price:>8.2f} = {line.amount:>9.2f}"
            for line in invoice.lines]
    rows.append(f"{'Subtotal':<38}{invoice.subtotal:>9.2f}")
    rows.append(f"{'Tax':<38}{invoice.tax:>9.2f}")
    rows.append(f"{'Total':<38}{invoice.total:>9.2f}")
    return "\n".join(rows)
