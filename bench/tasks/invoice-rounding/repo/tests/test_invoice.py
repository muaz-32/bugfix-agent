from invoicing.invoice import Invoice
from invoicing.render import render


def test_simple_invoice():
    inv = Invoice(tax_rate=0.1)
    inv.add("Notebook", 19.99, 2)
    inv.add("Pen", 1.5)
    assert inv.subtotal == 41.48
    assert inv.tax == 4.15
    assert inv.total == 45.63


def test_render():
    inv = Invoice()
    inv.add("Notebook", 2.0, 3)
    text = render(inv)
    assert "Total" in text and "6.00" in text
