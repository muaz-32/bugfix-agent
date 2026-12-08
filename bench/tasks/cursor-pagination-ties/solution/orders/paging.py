"""Cursor-based pagination of orders, newest first."""
import base64


def _key(order) -> tuple[int, int]:
    # created_at alone isn't unique; the id breaks ties so every order has one position.
    return (order.created_at, order.id)


def encode_cursor(order) -> str:
    created_at, order_id = _key(order)
    return base64.urlsafe_b64encode(f"{created_at}:{order_id}".encode()).decode()


def decode_cursor(cursor: str) -> tuple[int, int]:
    try:
        created_at, order_id = base64.urlsafe_b64decode(cursor.encode()).decode().split(":")
        return int(created_at), int(order_id)
    except (ValueError, UnicodeDecodeError) as e:
        raise ValueError(f"invalid cursor: {cursor!r}") from e


def list_page(orders, limit: int = 20, cursor: str | None = None):
    """One page of orders, newest first, plus the cursor for the next page (None on the last page)."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    items = sorted(orders, key=_key, reverse=True)
    if cursor is not None:
        before = decode_cursor(cursor)
        items = [o for o in items if _key(o) < before]
    page = items[:limit]
    next_cursor = encode_cursor(page[-1]) if len(items) > limit else None
    return page, next_cursor
