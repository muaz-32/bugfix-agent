"""Cursor-based pagination of orders, newest first."""
import base64


def encode_cursor(order) -> str:
    return base64.urlsafe_b64encode(str(order.created_at).encode()).decode()


def decode_cursor(cursor: str) -> int:
    try:
        return int(base64.urlsafe_b64decode(cursor.encode()).decode())
    except (ValueError, UnicodeDecodeError) as e:
        raise ValueError(f"invalid cursor: {cursor!r}") from e


def list_page(orders, limit: int = 20, cursor: str | None = None):
    """One page of orders, newest first, plus the cursor for the next page (None on the last page)."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    items = sorted(orders, key=lambda o: o.created_at, reverse=True)
    if cursor is not None:
        before = decode_cursor(cursor)
        items = [o for o in items if o.created_at < before]
    page = items[:limit]
    next_cursor = encode_cursor(page[-1]) if len(items) > limit else None
    return page, next_cursor
