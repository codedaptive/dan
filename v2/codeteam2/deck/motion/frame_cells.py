"""The overlay cells whose style changed at time t: the cheap per-frame draw."""
import math

from ._gauge import FPS
from .cells import Cell
from .state import State

# A one-second cycle keeps the alive pulse perceptible without rapid flicker.
PULSE_S = 1.0


def frame_cells(tagged: list[Cell], t: float, state: State) -> list[tuple[int, int, str, str | None]]:
    """Restyle only overlays; compare per cell so moving heads do not repaint their whole segment."""
    if tagged is not state._cells and tagged != state._cells:
        state.retarget(tagged)
    tick = math.floor(t * FPS)
    shade = (0, 1, 2, 1)[min(3, int((t % PULSE_S) * 4 / PULSE_S))]
    out = []
    for span in state._spans:
        styles = span.paint(t, tick, shade, state.flash_until)
        if styles is None:
            continue
        for i, style in enumerate(styles):
            pos = (span.y, span.x + i)
            if state._drawn.get(pos) != style:
                state._drawn[pos] = style
                out.append((*pos, *style))
    return out
