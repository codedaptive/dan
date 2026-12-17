# codechi:test rit
"""Tests for the deck's motion engine over render(motion=True) (SPEC-deck-motion §A): frames move only tagged
cells."""
from dan.deck.motion.state import State as motion_State
from dan.deck.motion.gauge import FPS as motion_FPS
from dan.deck.motion.cells import cells as motion_cells
from dan.deck.motion.frame import frame as motion_frame
from dan.deck.render.render import render

import pytest

from dan.testing.deck import NOW, changed, fleet_snapshot, grid, render_snapshot, tagged_span


@pytest.mark.parametrize("snapshot,team", [(render_snapshot, "alpha"), (fleet_snapshot, "team-0")])
def test_two_frames_of_one_render_differ_only_in_tagged_cells(snapshot, team):
    rows = render(snapshot(), 120, height=60, motion=True, flash={(team, 9)})
    cells = motion_cells(rows)
    state = motion_State()
    state.retarget(cells)
    a, b = (grid(motion_frame(rows, NOW + k / motion_FPS, state)) for k in (0.5, 2.5))
    moved = changed(a, b)
    assert moved <= tagged_span(cells)
    if snapshot is fleet_snapshot:
        assert moved, "nothing moved at 60 working sessions"
