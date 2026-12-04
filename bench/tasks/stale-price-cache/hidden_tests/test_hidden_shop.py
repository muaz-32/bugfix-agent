from shop.catalog import Catalog
from shop.checkout import Cart
from shop.store import MemoryStore


def test_price_change_after_viewing():
    catalog = Catalog(MemoryStore({"A": 10.0}))
    assert catalog.price("A") == 10.0
    catalog.set_price("A", 12.5)
    assert catalog.price("A") == 12.5


def test_checkout_uses_new_price():
    catalog = Catalog(MemoryStore({"A": 10.0, "B": 1.0}))
    cart = Cart(catalog)
    cart.add("A", 2)
    cart.add("B")
    assert cart.total() == 21.0
    catalog.set_price("A", 12.5)
    assert cart.total() == 26.0
