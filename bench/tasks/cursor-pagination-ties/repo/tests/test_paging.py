import pytest

from orders.export import export_csv, iter_orders
from orders.models import Order
from orders.paging import list_page

ORDERS = [Order(i, 1_700_000_000 + i, 100 * i) for i in range(25)]


def test_first_page_newest_first():
    page, cursor = list_page(ORDERS, 10)
    assert [o.id for o in page] == list(range(24, 14, -1))
    assert cursor is not None


def test_walk_all_pages():
    assert [o.id for o in iter_orders(ORDERS, 10)] == list(range(24, -1, -1))


def test_last_page_has_no_cursor():
    assert list_page(ORDERS, 25)[1] is None


def test_bad_input():
    with pytest.raises(ValueError):
        list_page(ORDERS, 0)
    with pytest.raises(ValueError):
        list_page(ORDERS, 10, "not a cursor!")


def test_export():
    text = export_csv(ORDERS[:3])
    assert text.splitlines()[0] == "id,created_at,total"
    assert len(text.splitlines()) == 4
