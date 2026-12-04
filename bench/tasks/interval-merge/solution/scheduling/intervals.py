"""Busy/free time calculations for a single day."""


def merge(intervals):
    """Merge overlapping (start, end) intervals."""
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def total_covered(intervals) -> float:
    return sum(end - start for start, end in merge(intervals))


def free_slots(busy, day_start, day_end):
    slots, cursor = [], day_start
    for start, end in merge(busy):
        if start > cursor:
            slots.append((cursor, min(start, day_end)))
        cursor = max(cursor, end)
    if cursor < day_end:
        slots.append((cursor, day_end))
    return slots
