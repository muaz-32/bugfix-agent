from pytest import approx

from weather.units import convert, f_to_c, format_temp


def test_fractional_results():
    assert f_to_c(70) == approx(21.111, abs=1e-3)
    assert f_to_c(0) == approx(-17.778, abs=1e-3)


def test_formatted():
    assert format_temp(f_to_c(70)) == "21.1°C"
    assert format_temp(f_to_c(0)) == "-17.8°C"


def test_convert():
    assert convert(50, "C") == approx(10.0)
