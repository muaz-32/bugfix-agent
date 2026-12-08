"""Load settings: defaults, overridden by APP_* environment variables."""
import copy
import os

from .defaults import DEFAULTS
from .env import overrides_from_env


class UnknownSetting(KeyError):
    pass


def coerce(value: str, default):
    """Convert an environment string to the type of the default value."""
    if isinstance(default, bool):
        return bool(value)
    if isinstance(default, int):
        return int(value)
    if isinstance(default, float):
        return float(value)
    if isinstance(default, list):
        return [item.strip() for item in value.split(",") if item.strip()]
    return value


def merge(defaults: dict, overrides: dict) -> dict:
    result = copy.deepcopy(defaults)
    for key, value in overrides.items():
        if key not in defaults:
            raise UnknownSetting(key)
        if isinstance(defaults[key], dict):
            result[key].update(value)
        else:
            result[key] = coerce(value, defaults[key])
    return result


def load(environ=None) -> dict:
    environ = os.environ if environ is None else environ
    return merge(DEFAULTS, overrides_from_env(environ))
