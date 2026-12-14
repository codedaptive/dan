"""Tests for the deck's motion engine over render(motion=True) (SPEC-deck-motion §A): frames move only tagged
cells."""
from dan.deck.motion.state import State as motion_State
from dan.deck.motion.gauge import FPS as motion_FPS
from dan.deck.motion.cells import cells as motion_cells
from dan.deck.motion.frame import frame as motion_frame
import unittest

from dan.testing.deck import NOW, changed, fleet_snapshot, grid, render_snapshot, tagged_span


class MotionIntegrationTests(unittest.TestCase):
    """The engine over render(motion=True) of render_snapshot and the 8-team, 60-session fleet: frames move only
    tagged cells. That stripping the motion render gives the still render is test_deck_tag's MotionTagTests."""

    def setUp(self):
        from dan.deck.render import render
        self.r = render
        self.fleet = fleet_snapshot()

    def snapshots(self):
        return [("render_snapshot", render_snapshot(), {("alpha", 9)}), ("fleet", self.fleet, {("team-0", 9)})]

    def test_two_frames_of_one_render_differ_only_in_tagged_cells(self):
        fps = motion_FPS
        for label, snap, flash in self.snapshots():
            with self.subTest(snapshot=label):
                rows = self.r.render(snap, 120, height=60, motion=True, flash=flash)
                cells = motion_cells(rows)
                state = motion_State()
                state.retarget(cells)
                a, b = (grid(motion_frame(rows, NOW + k / fps, state)) for k in (0.5, 2.5))
                self.assertLessEqual(changed(a, b), tagged_span(cells))
                if label == "fleet":
                    self.assertTrue(changed(a, b), "nothing moved at 60 working sessions")
