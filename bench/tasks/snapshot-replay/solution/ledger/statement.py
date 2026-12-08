"""Customer statements."""


def statement_lines(store, after_seq: int) -> list[str]:
    """The transactions after event `after_seq`, where the previous statement ended."""
    lines = []
    for event in store.all():
        if event.seq <= after_seq:
            continue
        sign = "+" if event.delta() > 0 else "-"
        lines.append(f"#{event.seq} {event.kind:<10} {sign}{event.amount / 100:.2f}")
    return lines
