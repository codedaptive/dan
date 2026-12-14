"""A full frame of the last render at time t, overlays applied, still text kept in runs."""
from itertools import groupby

from ..model.row import Row
from .cells import cells
from .frame_cells import frame_cells
from .state import State
from .strip import strip


def frame(rows: list[Row], t: float, state: State) -> list[Row]:
    """Full draw from the last render, advancing the same easing clock as the small frame overlay."""
    tagged = cells(rows)
    frame_cells(tagged, t, state)
    out = []
    for y, row in enumerate(strip(rows)):
        x, drawn = 0, []
        for text, colour in row:
            for ch in text:
                drawn.append(state._drawn.get((y, x), (ch, colour)))
                x += 1
        # Full draws keep runs intact so still text does not become thousands of curses calls.
        out.append([("".join(ch for ch, _ in run), colour)
                    for colour, run in groupby(drawn, key=lambda style: style[1])])
    return out
