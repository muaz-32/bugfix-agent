"""Helpers for nested sequences."""


def flatten(items) -> list:
    """Flatten arbitrarily nested lists/tuples into one flat list."""
    result = []
    for item in items:
        if isinstance(item, (list, tuple)):
            result.extend(flatten(item))
        else:
            result.append(item)
    return result


def unique_flat(items) -> list:
    """flatten(), keeping only the first occurrence of each value."""
    seen, result = set(), []
    for item in flatten(items):
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result
