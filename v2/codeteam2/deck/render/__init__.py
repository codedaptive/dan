"""Flightdeck-style boxes and gauges from a deck snapshot, without source reads.

render() returns rows of (text, colour-word) segments. At 120 columns the cursor's team scrolls beside a
docked right column; narrower screens stack them. Some rows use _fit to budget required and optional fields,
while mail and flags use _wrap. With a height, header, fleet, alerts and keys are pinned when
space permits; the middle windows team rows, trims lists with `+n more`, and fits dock panels to the room.
BUILDS, log and DISK stay whole or absent. Missing readings generally show `?`.
With motion on, animated segments carry extra colour words starting with `~` (pulse, sweep, flow, flash, ease);
the texts are the same either way, and draw() ignores those words.

One symbol per module; this package re-exports the names code outside it reads (_live.py).
"""
from ._colour_attrs import _colour_attrs
from .draw import draw
from .render import render
from .visible import visible
