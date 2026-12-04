from api.pagination import paginate, total_pages


def test_partial_last_page():
    assert total_pages(21, 10) == 3
    assert paginate(list(range(21)), 3).items == [20]
    assert paginate(list(range(21)), 2).has_next


def test_fewer_items_than_a_page():
    assert total_pages(5, 10) == 1
    assert paginate(list(range(5)), 1).total_pages == 1


def test_empty():
    assert total_pages(0, 10) == 0
