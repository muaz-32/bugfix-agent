"""Read overrides from APP_* environment variables."""

PREFIX = "APP_"


def overrides_from_env(environ) -> dict:
    """APP_DEBUG=1 -> {"debug": "1"}; APP_DB__PORT=5433 -> {"db": {"port": "5433"}}."""
    out: dict = {}
    for key, value in environ.items():
        if not key.startswith(PREFIX):
            continue
        path = key[len(PREFIX):].lower().split("__")
        node = out
        for part in path[:-1]:
            node = node.setdefault(part, {})
        node[path[-1]] = value
    return out
