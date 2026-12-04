"""Human-friendly durations."""


def split_duration(seconds: int) -> tuple[int, int, int]:
    if seconds < 0:
        raise ValueError("duration can't be negative")
    hours = seconds // 3600
    minutes = seconds % 3600 // 60
    secs = seconds % 60
    return hours, minutes, secs


def format_duration(seconds: float) -> str:
    h, m, s = split_duration(int(seconds))
    parts = []
    if h:
        parts.append(f"{h}h")
    if m:
        parts.append(f"{m}m")
    if s or not parts:
        parts.append(f"{s}s")
    return " ".join(parts)
