from collections_util.nested import flatten, unique_flat


def test_numbers():
    assert flatten([1, [2, [3, 4]], 5]) == [1, 2, 3, 4, 5]


def test_tuples():
    assert flatten([(1, 2), [3, (4,)]]) == [1, 2, 3, 4]


def test_unique():
    assert unique_flat([1, [1, 2], [2, 3]]) == [1, 2, 3]
