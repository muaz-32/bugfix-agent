import pytest

from lookup.sorted_index import PriceTable, contains, find


def test_find_middle():
    assert find([1, 3, 5, 7, 9], 5) == 2


def test_missing():
    assert find([1, 3, 5, 7, 9], 4) == -1
    assert not contains([10, 20, 30], 25)


def test_price_table():
    table = PriceTable([("B2", 7.0), ("A1", 5.0), ("C3", 9.0)])
    assert table.price_for("B2") == 7.0
    with pytest.raises(KeyError):
        table.price_for("Z9")
