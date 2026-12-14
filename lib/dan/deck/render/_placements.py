"""Where each segment of the rows lands on the screen."""
from ..model.row import Row
from ._clip import _clip


def _placements(rows: list[Row], height: int, width: int) -> list[tuple[int, int, str, str | None]]:
    """Clip segments to the screen; omit the bottom-right cell to avoid curses' scroll/error on writing it."""
    out = []
    for y, row in enumerate(rows[:max(0, height)]):
        x = 0
        for text, colour in _clip(row, width - (y == height - 1)):
            if text:
                out.append((y, x, text, colour))
            x += len(text)
    return out
