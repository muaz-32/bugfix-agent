"""Measuring and fitting text for terminal output."""
import unicodedata


def char_width(ch: str) -> int:
    """Columns one character takes: 0 for combining marks, 2 for wide (East Asian) characters."""
    if unicodedata.combining(ch) or unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    return 1


def display_width(text: str) -> int:
    """How many terminal columns `text` takes up."""
    return sum(char_width(ch) for ch in text)


def pad(text: str, width: int, align: str = "left") -> str:
    """Pad `text` with spaces to `width` columns."""
    gap = max(0, width - display_width(text))
    return text + " " * gap if align == "left" else " " * gap + text


def truncate(text: str, width: int, ellipsis: str = "…") -> str:
    """Cut `text` to at most `width` columns, ending with an ellipsis if it was cut."""
    if display_width(text) <= width:
        return text
    limit = max(0, width - display_width(ellipsis))
    out, used = [], 0
    for ch in text:
        w = char_width(ch)
        if used + w > limit:
            break
        out.append(ch)
        used += w
    return "".join(out) + ellipsis
