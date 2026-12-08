import pytest

from settings.defaults import DEFAULTS
from settings.load import UnknownSetting, load
from settings.validate import SettingsError, validate


def test_defaults():
    assert validate(load({})) == DEFAULTS


def test_int_float_and_list():
    s = validate(load({"APP_WORKERS": "8", "APP_TIMEOUT": "2.5", "APP_FEATURES": "search, export"}))
    assert (s["workers"], s["timeout"], s["features"]) == (8, 2.5, ["search", "export"])


def test_true_values():
    assert load({"APP_DEBUG": "1"})["debug"] is True


def test_other_variables_ignored():
    assert load({"HOME": "/root", "PATH": "/bin"}) == DEFAULTS


def test_unknown_setting():
    with pytest.raises(UnknownSetting):
        load({"APP_COLOUR": "blue"})


def test_validation():
    with pytest.raises(SettingsError):
        validate(load({"APP_WORKERS": "0"}))
