from scheduling.intervals import free_slots, merge, total_covered


def test_merge_unsorted():
    assert merge([(5, 7), (1, 3), (2, 4)]) == [(1, 4), (5, 7)]


def test_total_unsorted():
    assert total_covered([(8, 10), (1, 5), (4, 9)]) == 9


def test_free_slots_unsorted():
    assert free_slots([(12, 13), (9, 10), (9.5, 11)], 8, 17) == [(8, 9), (11, 12), (13, 17)]
