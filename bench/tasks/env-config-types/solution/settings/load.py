"""Load settings: defaults, overridden by APP_* environment variables."""
import copy
import os

from .defaults import DEFAULTS
from .env import overrides_from_env


TRUE_WORDS = {"1", "true", "yes", "on"}
FALSE_WORDS = {"0", "false", "no", "off"}


class UnknownSetting(KeyError):
    pass


def coerce(value: str, default):
    """Convert an environment string to the type of the default value."""
    if isinstance(default, bool):
        word = value.strip().lower()
        if word in TRUE_WORDS:
            return True
        if word in FALSE_WORDS:
            return False
        raise ValueError(f"not a boolean: {value!r} (use true/false, 1/0, yes/no or on/off)")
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
            if not isinstance(value, dict):
                raise ValueError(f"{key} is a group of settings, not a single value")
            result[key] = merge(defaults[key], value)
        else:
            result[key] = coerce(value, defaults[key])
    return result


def load(environ=None) -> dict:
    environ = os.environ if environ is None else environ
    return merge(DEFAULTS, overrides_from_env(environ))
