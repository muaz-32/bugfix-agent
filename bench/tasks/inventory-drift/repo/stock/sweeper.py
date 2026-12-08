"""Background job that frees stock held by abandoned checkouts."""


def sweep_expired(inventory) -> int:
    """Expire every hold whose time is up. Returns how many were expired."""
    now = inventory.clock()
    expired = 0
    for reservation in inventory.reservations():
        if reservation.state == "held" and reservation.expires_at <= now:
            inventory.expire(reservation)
            expired += 1
    return expired
