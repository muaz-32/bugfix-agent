import pytest

from weather.units import c_to_f, convert, f_to_c, format_temp


def test_c_to_f():
    assert c_to_f(100) == 212
    assert c_to_f(0) == 32


def test_f_to_c_round_numbers():
    assert f_to_c(212) == 100
    assert f_to_c(32) == 0


def test_format():
    assert format_temp(21.456) == "21.5°C"


def test_unknown_unit():
    with pytest.raises(ValueError):
        convert(1, "K")
