"""Parse URL query strings."""
from urllib.parse import unquote_plus as unquote


def parse_query(qs: str) -> dict[str, list[str]]:
    params: dict[str, list[str]] = {}
    for pair in qs.lstrip("?").split("&"):
        if not pair:
            continue
        key, _, value = pair.partition("=")
        params.setdefault(unquote(key), []).append(unquote(value))
    return params


def get_param(qs: str, name: str, default=None):
    values = parse_query(qs).get(name)
    return values[0] if values else default
