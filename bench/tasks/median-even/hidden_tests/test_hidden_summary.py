from stats.summary import describe, median


def test_median_even():
    assert median([1, 2, 3, 4]) == 2.5
    assert median([4, 1, 3, 2]) == 2.5
    assert median([7, 9]) == 8


def test_describe_even():
    assert describe([1, 2, 3, 10])["median"] == 2.5
