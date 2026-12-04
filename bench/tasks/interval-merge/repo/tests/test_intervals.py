from scheduling.intervals import free_slots, merge, total_covered


def test_merge_sorted():
    assert merge([(1, 3), (2, 4), (5, 7)]) == [(1, 4), (5, 7)]


def test_touching():
    assert merge([(1, 2), (2, 3)]) == [(1, 3)]


def test_total():
    assert total_covered([(1, 5), (4, 9)]) == 8


def test_free_slots():
    assert free_slots([(9, 10), (12, 13)], 8, 17) == [(8, 9), (10, 12), (13, 17)]
