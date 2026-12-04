"""Compare release versions like "2.4.1"."""


def parse(version: str) -> tuple:
    """Split "1.2.3" (optionally "v1.2.3") into its parts."""
    return tuple(int(part) for part in version.strip().lstrip("v").split("."))


def is_newer(candidate: str, current: str) -> bool:
    """True if `candidate` is a later release than `current`."""
    return parse(candidate) > parse(current)


def latest(versions: list[str]) -> str:
    """The most recent version in the list."""
    return max(versions, key=parse)
