"""Flightdeck-style boxes and gauges from a deck snapshot, without source reads.

render() returns rows of (text, colour-word) segments. At 120 columns the cursor's team scrolls beside a
docked right column; narrower screens stack them. Some rows use _fit to budget required and optional fields,
while mail, flags and worktree parts use _wrap. With a height, header, fleet, alerts and keys are pinned when
space permits; the middle windows team rows, trims lists with `+n more`, and fits dock panels to the room.
BUILDS and log stay whole or absent; DISK drops detail before its team rows. Missing readings generally show `?`.
With motion on, animated segments carry extra colour words starting with `~` (pulse, sweep, flow, flash, ease);
the texts are the same either way, and draw() ignores those words.

One symbol per module; this package re-exports the names code outside it reads (app.py, test_deck_web_page.py,
test_deck_motion.py).
"""
from ._colour_attrs import _colour_attrs
from ._lanes import _pips
from ._placements import _placements
from .draw import draw
from .palette import PALETTE
from .render import render
from .visible import visible
