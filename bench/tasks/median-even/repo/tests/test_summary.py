import pytest

from stats.summary import describe, mean, median


def test_mean():
    assert mean([1, 2, 3]) == 2


def test_median_odd():
    assert median([3, 1, 2]) == 2


def test_describe_single():
    assert describe([5]) == {"count": 1, "mean": 5, "median": 5, "min": 5, "max": 5}


def test_empty_raises():
    with pytest.raises(ValueError):
        median([])
