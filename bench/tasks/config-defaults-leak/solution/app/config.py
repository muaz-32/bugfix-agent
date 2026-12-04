"""Application configuration with nested defaults."""
import copy

DEFAULTS = {
    "debug": False,
    "database": {"host": "localhost", "port": 5432},
    "cache": {"ttl": 300},
}


def build_config(overrides=None) -> dict:
    config = copy.deepcopy(DEFAULTS)
    for key, value in (overrides or {}).items():
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            config[key].update(value)
        else:
            config[key] = value
    return config
