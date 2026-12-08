"""Plain-text tables."""
from .width import display_width, pad, truncate


def render(headers, rows, max_width: int = 24, align=None) -> str:
    """Render rows as a table with ' | ' between columns and a rule under the header."""
    align = align or {}
    cells = [[truncate(str(cell), max_width) for cell in row] for row in [headers, *rows]]
    widths = [max(display_width(row[i]) for row in cells) for i in range(len(headers))]
    lines = []
    for n, row in enumerate(cells):
        lines.append(" | ".join(
            pad(cell, widths[i], align.get(headers[i], "left")) for i, cell in enumerate(row)))
        if n == 0:
            lines.append("-+-".join("-" * w for w in widths))
    return "\n".join(lines)
