"""Tests for the deck's motion engine over render(motion=True) (SPEC-deck-motion §A): frames move only tagged
cells, and the frame loop's CPU cost is measured."""
import sys
import time
import unittest
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from deck_support import NOW, changed, fleet_snapshot, grid, render_snapshot, tagged_span  # noqa: E402
from codeteam2.deck.render.palette import PALETTE  # noqa: E402


class MotionIntegrationTests(unittest.TestCase):
    """The engine over render(motion=True): frames move only tagged cells, and the frame loop's CPU cost is measured
    at 8 teams and 60 sessions. That stripping the motion render gives the still render is test_deck_tag's
    MotionTagTests."""

    @pytest.fixture
    def motion_capture(self, capsys):
        self.motion_capsys = capsys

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

    def frame_cost(self, width):
        """CPU seconds per frame of frame_cells plus a fake addstr per drawn cell: best of 5 batches of 60."""
        rows = self.r.render(self.fleet, width, height=60, motion=True)
        cells = self.m.cells(rows)
        state = self.m.State()
        state.retarget(cells)
        self.m.frame(rows, NOW, state)
        attrs = {word: 1 << i for i, word in enumerate([*PALETTE, "pulse2", "pulse3", "orange", "bold"])}
        screen, drawn, best, t = {}, 0, float("inf"), NOW

        def addstr(y, x, text, attr):
            screen[(y, x)] = (text, attr)

        for _ in range(5):
            start = time.process_time()
            for _ in range(60):
                t += 1 / self.m.FPS
                for y, x, text, colour in self.m.frame_cells(cells, t, state):
                    attr = 0
                    for word in (colour or "").split():
                        attr |= attrs.get(word, 0)
                    addstr(y, x, text, attr)
                    drawn += 1
            best = min(best, (time.process_time() - start) / 60)
        self.assertTrue(drawn, "no cell was drawn in 300 frames")
        return best

    @pytest.mark.usefixtures("motion_capture")
    def test_the_frame_loop_cpu_cost_is_measured(self):
        """Report the best mean frame CPU cost times FPS, without gating on elapsed CPU time."""
        for width in (120, 200):
            with self.subTest(width=width):
                share = self.frame_cost(width) * self.m.FPS
                with self.motion_capsys.disabled():
                    print(f"motion frame CPU {width}x60 at {self.m.FPS} fps: {share:.6%} of a core", flush=True)


if __name__ == "__main__":
    unittest.main()
