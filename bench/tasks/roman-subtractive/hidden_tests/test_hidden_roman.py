from numerals.roman import to_int, to_roman


def test_subtractive():
    assert to_int("IV") == 4
    assert to_int("IX") == 9
    assert to_int("XL") == 40
    assert to_int("MCMXCIV") == 1994


def test_round_trip():
    for n in range(1, 400):
        assert to_int(to_roman(n)) == n
