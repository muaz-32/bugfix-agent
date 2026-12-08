"""Measuring and fitting text for terminal output."""


def display_width(text: str) -> int:
    """How many terminal columns `text` takes up."""
    return len(text)


def pad(text: str, width: int, align: str = "left") -> str:
    """Pad `text` with spaces to `width` columns."""
    gap = max(0, width - display_width(text))
    return text + " " * gap if align == "left" else " " * gap + text


def truncate(text: str, width: int, ellipsis: str = "…") -> str:
    """Cut `text` to at most `width` columns, ending with an ellipsis if it was cut."""
    if len(text) <= width:
        return text
    return text[: max(0, width - 1)] + ellipsis
