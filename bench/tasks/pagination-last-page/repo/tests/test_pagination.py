import pytest

from api.pagination import paginate, total_pages


def test_exact_pages():
    assert total_pages(20, 10) == 2


def test_second_page():
    page = paginate(list(range(20)), 2)
    assert page.items == list(range(10, 20))
    assert not page.has_next


def test_has_next():
    assert paginate(list(range(20)), 1).has_next


def test_bad_arguments():
    with pytest.raises(ValueError):
        total_pages(5, 0)
    with pytest.raises(ValueError):
        paginate([1, 2], 0)
