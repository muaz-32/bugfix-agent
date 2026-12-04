import pytest

from shop.catalog import Catalog
from shop.checkout import Cart
from shop.store import MemoryStore, UnknownProduct


def test_cart_total():
    cart = Cart(Catalog(MemoryStore({"A": 2.5, "B": 4.0})))
    cart.add("A", 2)
    cart.add("B")
    assert cart.total() == 9.0


def test_prices_are_cached():
    store = MemoryStore({"A": 2.5})
    catalog = Catalog(store)
    catalog.price("A")
    catalog.price("A")
    assert store.reads == 1


def test_removed_product():
    catalog = Catalog(MemoryStore({"A": 2.5}))
    catalog.price("A")
    catalog.remove("A")
    with pytest.raises(UnknownProduct):
        catalog.price("A")


def test_negative_price():
    with pytest.raises(ValueError):
        Catalog(MemoryStore({"A": 1})).set_price("A", -1)
