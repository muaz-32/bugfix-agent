import pytest

from numerals.roman import to_int, to_roman


def test_additive():
    assert to_int("III") == 3
    assert to_int("viii") == 8
    assert to_int("MDCLXVI") == 1666


def test_to_roman():
    assert to_roman(4) == "IV"
    assert to_roman(1994) == "MCMXCIV"


def test_invalid():
    with pytest.raises(ValueError):
        to_int("ABC")
    with pytest.raises(ValueError):
        to_roman(0)
