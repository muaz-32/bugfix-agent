import random

from orders.export import export_csv, iter_orders
from orders.models import Order


def make(n, per_second):
    orders = [Order(i, 1_700_000_000 + i // per_second, 100 * i) for i in range(n)]
    random.Random(7).shuffle(orders)
    return orders


def check(got, n):
    ids = [o.id for o in got]
    assert sorted(ids) == list(range(n)), "every order exactly once"
    times = [o.created_at for o in got]
    assert times == sorted(times, reverse=True), "newest first"


def test_many_orders_per_second():
    check(list(iter_orders(make(50, 7), page_size=10)), 50)


def test_page_size_one():
    check(list(iter_orders(make(9, 3), page_size=1)), 9)


def test_all_in_one_second():
    check(list(iter_orders(make(12, 100), page_size=5)), 12)


def test_export_has_every_order():
    assert len(export_csv(make(30, 10), page_size=4).splitlines()) == 31
