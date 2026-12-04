from lookup.sorted_index import PriceTable, find


def test_ends():
    assert find([1, 3, 5, 7], 7) == 3
    assert find([1, 3, 5, 7], 1) == 0


def test_single_and_empty():
    assert find([42], 42) == 0
    assert find([], 1) == -1


def test_every_element():
    items = list(range(0, 50, 5))
    for i, value in enumerate(items):
        assert find(items, value) == i


def test_price_table_ends():
    table = PriceTable([("A1", 5.0), ("B2", 7.0), ("C3", 9.0)])
    assert table.price_for("A1") == 5.0
    assert table.price_for("C3") == 9.0
