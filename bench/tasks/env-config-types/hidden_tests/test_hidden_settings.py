import pytest

from settings.load import load
from settings.validate import validate


@pytest.mark.parametrize("raw", ["false", "FALSE", "False", "0", "no", "off"])
def test_false_values(raw):
    assert load({"APP_DEBUG": raw})["debug"] is False


@pytest.mark.parametrize("raw", ["true", "TRUE", "1", "yes", "On"])
def test_true_values(raw):
    assert load({"APP_DEBUG": raw})["debug"] is True


def test_invalid_boolean_is_an_error():
    with pytest.raises(ValueError):
        load({"APP_DEBUG": "maybe"})


def test_nested_settings_get_types():
    s = validate(load({"APP_DB__PORT": "6543", "APP_DB__SSL": "false", "APP_DB__HOST": "db.internal"}))
    assert s["db"] == {"host": "db.internal", "port": 6543, "ssl": False}
