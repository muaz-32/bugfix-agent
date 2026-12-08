"""Check settings before the app starts."""


class SettingsError(ValueError):
    pass


def _get(settings: dict, path: str):
    node = settings
    for part in path.split("."):
        node = node[part]
    return node


CHECKS = [
    ("debug", bool), ("workers", int), ("timeout", float), ("name", str),
    ("db.host", str), ("db.port", int), ("db.ssl", bool),
]


def validate(settings: dict) -> dict:
    for path, kind in CHECKS:
        value = _get(settings, path)
        if kind is bool and not isinstance(value, bool):
            raise SettingsError(f"{path} must be true or false")
        if kind is int and (isinstance(value, bool) or not isinstance(value, int)):
            raise SettingsError(f"{path} must be an int")
        if kind is float and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise SettingsError(f"{path} must be a number")
        if kind is str and not isinstance(value, str):
            raise SettingsError(f"{path} must be text")
    if settings["workers"] < 1:
        raise SettingsError("workers must be at least 1")
    return settings
