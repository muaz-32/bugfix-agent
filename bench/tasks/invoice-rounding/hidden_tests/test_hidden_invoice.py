from invoicing.invoice import Invoice, Line


def test_half_cent_rounds_up():
    assert Line("pen", 1.005).amount == 1.01
    assert Line("ink", 2.675).amount == 2.68


def test_tax_rounds_half_up():
    inv = Invoice(tax_rate=0.0125)
    inv.add("Service", 10.0)
    assert inv.tax == 0.13
    assert inv.total == 10.13


def test_amounts_are_floats():
    inv = Invoice(tax_rate=0.0125)
    inv.add("Service", 10.0)
    assert isinstance(inv.total, float)
