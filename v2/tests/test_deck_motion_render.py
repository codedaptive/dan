"""Tests for the deck's motion engine over render(motion=True) (SPEC-deck-motion §A): frames move only tagged
cells."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_support import NOW, changed, fleet_snapshot, grid, render_snapshot, tagged_span  # noqa: E402


class MotionIntegrationTests(unittest.TestCase):
    """The engine over render(motion=True) of render_snapshot and the 8-team, 60-session fleet: frames move only
    tagged cells. That stripping the motion render gives the still render is test_deck_tag's MotionTagTests."""

    def setUp(self):
        from codeteam2.deck import motion, render
        self.m, self.r = motion, render
        self.fleet = fleet_snapshot()

    def snapshots(self):
        return [("render_snapshot", render_snapshot(), {("alpha", 9)}), ("fleet", self.fleet, {("team-0", 9)})]

    def test_two_frames_of_one_render_differ_only_in_tagged_cells(self):
        fps = self.m.FPS
        for label, snap, flash in self.snapshots():
            with self.subTest(snapshot=label):
                rows = self.r.render(snap, 120, height=60, motion=True, flash=flash)
                cells = self.m.cells(rows)
                state = self.m.State()
                state.retarget(cells)
                a, b = (grid(self.m.frame(rows, NOW + k / fps, state)) for k in (0.5, 2.5))
                self.assertLessEqual(changed(a, b), tagged_span(cells))
                if label == "fleet":
                    self.assertTrue(changed(a, b), "nothing moved at 60 working sessions")


if __name__ == "__main__":
    unittest.main()
