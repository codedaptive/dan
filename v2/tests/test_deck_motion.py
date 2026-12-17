# codechi:test rit
"""Motion engine tests over tagged render rows (SPEC-deck-motion §A)."""
import importlib
import math
import sys
import unittest
from unittest.mock import patch

from dan.deck.motion.state import State
from dan.deck.motion.gauge import FPS
from dan.deck.motion.cells import cells as motion_cells
from dan.deck.enabled import enabled as motion_enabled
from dan.deck.motion.frame import frame as motion_frame
from dan.deck.motion.frame_cells import frame_cells as motion_frame_cells
from dan.deck.motion.strip import strip as motion_strip
from dan.testing.deck import NOW, changed, grid, tagged_span, words

PULSE_SHADES = {"green", "pulse2", "pulse3"}
CTX_KEY = "row:alpha/a:ctx"
FLASH_KEYS = {("alpha", 41), "alpha:41"}


def gauge(rows, x0, width, y=0):
    """The text and colour words of the cells y, x0..x0+width-1 of rows."""
    g = grid(rows)
    return "".join(g[(y, x)][0] for x in range(x0, x0 + width)), [g[(y, x)][1] for x in range(x0, x0 + width)]


def mail_snapshot(max_id=41, ids=(41, 40)):
    """alpha's log holds ids, max_id given; beta's messages are unreadable (None), as collect gives a failed store."""
    last = [{"id": i, "ts": NOW, "sender": "Orc-Alpha", "kind": "REQUEST", "recipient": "Coord-a", "text": "hi"}
            for i in ids]
    return {"teams": [{"name": "alpha", "messages": {"max_id": max_id, "last": last}},
                      {"name": "beta", "messages": None}]}


class MotionTests(unittest.TestCase):
    """The motion package on hand-built tagged rows: the switch, strip, cells and the frames."""

    def setUp(self):
        from dan.deck.motion.gauge import EASE_FRAMES
        from dan.deck.motion.frame_cells import PULSE_S
        from dan.deck.motion.state import FLASH_S
        self.EASE_FRAMES, self.FLASH_S, self.PULSE_S = EASE_FRAMES, FLASH_S, PULSE_S

    def frame_at(self, rows, t, state=None):
        return motion_frame(rows, t, State() if state is None else state)

    def test_importing_motion_does_not_import_curses(self):
        import dan.deck
        with patch.object(dan.deck, "motion"), patch.object(dan.deck, "enabled"), patch.dict(sys.modules):
            for name in list(sys.modules):
                if name in {"curses", "dan.deck.enabled"} or name.startswith("dan.deck.motion"):
                    del sys.modules[name]
            # Exercise the same modules that the former package initializer loaded.
            for module in ("enabled", "motion", "motion.gauge", "motion.cells", "motion.frame",
                           "motion.frame_cells", "motion.state", "motion.strip"):
                importlib.import_module(f"dan.deck.{module}")
            self.assertNotIn("curses", sys.modules)

    def test_enabled_is_off_with_the_flag_a_non_empty_no_motion_or_a_dumb_terminal(self):
        for no_motion, env, on in ((False, {"TERM": "xterm-256color"}, True),
                                   (True, {"TERM": "xterm-256color"}, False),
                                   (False, {"NO_MOTION": "1", "TERM": "xterm-256color"}, False),
                                   (False, {"NO_MOTION": "", "TERM": "xterm-256color"}, True),
                                   (False, {"TERM": "dumb"}, False)):
            with self.subTest(no_motion=no_motion, env=env):
                self.assertEqual(bool(motion_enabled(no_motion, env)), on)

    def test_strip_removes_every_tilde_word_and_leaves_an_emptied_colour_none(self):
        for rows, stripped in (([[("ab", None), ("●", "green ~pulse"), ("x", "dim")],
                                 [("▰▰", "~ease:row:alpha/a:ctx"), ("━━", "green bold ~flow ~flash:alpha:41")]],
                                [[("ab", None), ("●", "green"), ("x", "dim")], [("▰▰", None), ("━━", "green bold")]]),
                               ([[("plain ", None), ("text", "blue bold")], []],
                                [[("plain ", None), ("text", "blue bold")], []])):
            with self.subTest(rows=rows):
                self.assertEqual(motion_strip(rows), stripped)

    def test_cells_lists_the_tagged_segments_with_x_in_cells_and_their_effects(self):
        rows = [[("▰▰", "green"), ("●", "green ~pulse"), (" ", None), ("██", "teal ~sweep")],
                [("─", "dim"), ("━━━", "blue ~flow ~flash:alpha:41")],
                [("ctx ", None), ("▰", "green ~ease:row:alpha/a:ctx"), ("▱", "~ease:row:alpha/a:ctx")]]
        got = sorted(motion_cells(rows), key=lambda c: (c[0], c[1]))
        self.assertEqual([c[:4] for c in got], [(0, 2, "●", "green"), (0, 4, "██", "teal"), (1, 1, "━━━", "blue"),
                                                (2, 4, "▰", "green"), (2, 5, "▱", None)])
        effects = [c[4] for c in got]
        self.assertEqual(effects[0], (("pulse", None),))
        self.assertEqual(effects[1], (("sweep", None),))
        self.assertEqual(len(effects[2]), 2, effects[2])
        self.assertEqual(effects[2][0], ("flow", None))
        self.assertEqual(effects[2][1][0], "flash")
        self.assertIn(effects[2][1][1], FLASH_KEYS)
        self.assertEqual(effects[3], (("ease", CTX_KEY),))
        self.assertEqual(effects[4], (("ease", CTX_KEY),))

    def test_two_frames_differ_only_inside_tagged_segments(self):
        rows = [[("ab ", None), ("●", "green ~pulse"), (" Lane-a ", "blue"), ("████", "teal ~sweep"), (" end", "dim")],
                [("agent ", None), ("━━━━━━", "blue ~flow"), (" ok", None)],
                [("ctx ", None), ("▰▰", "green ~ease:row:alpha/a:ctx"), ("▱▱▱▱", "faint ~ease:row:alpha/a:ctx")]]
        cells = motion_cells(rows)
        state = State()
        state.retarget(cells)
        fps = FPS
        a, b = (grid(self.frame_at(rows, 10.0 + k / fps, state)) for k in (0.5, 2.5))
        diff = changed(a, b)
        self.assertTrue(diff, "the frames are identical")
        self.assertLessEqual(diff, tagged_span(cells))
        still = grid(motion_strip(rows))
        for pos in still.keys() - tagged_span(cells):
            self.assertEqual(a[pos], still[pos], pos)
            self.assertEqual(b[pos], still[pos], pos)

    def test_a_frame_carries_no_tilde_word(self):
        rows = [[("●", "green ~pulse"), ("██", "teal ~sweep"), ("━━", "blue ~flow ~flash:alpha:41")]]
        for _, colour in self.frame_at(rows, 3.3)[0]:
            self.assertFalse(any(w.startswith("~") for w in words(colour)), colour)

    def test_pulse_at_phase_zero_is_the_still_frame(self):
        rows = [[("ab ", None), ("●", "green ~pulse"), (" Lane-a", "blue")]]
        for t in (0.0, 3 * self.PULSE_S):
            self.assertEqual(grid(self.frame_at(rows, t)), grid(motion_strip(rows)), t)

    def test_pulse_changes_shade_within_one_pulse(self):
        rows = [[("●", "green ~pulse")]]
        shades = set()
        for k in range(FPS):
            colour = grid(self.frame_at(rows, k * self.PULSE_S / FPS))[(0, 0)][1]
            self.assertEqual(len(colour), 1, colour)
            shades |= colour
        self.assertEqual(shades, PULSE_SHADES)

    def test_sweep_and_flow_heads_move_one_cell_a_frame_and_wrap(self):
        for text, colour, effect in (("████", "teal", "sweep"), ("━━━━━", "blue", "flow")):
            with self.subTest(effect=effect):
                rows = [[("ab", None), (text, f"{colour} ~{effect}")]]
                cycle = len(text) + 2
                for k in range(2 * cycle + 1):
                    g = grid(self.frame_at(rows, (k + 0.5) / FPS))
                    for i in range(len(text)):
                        want = {"sky", "bold"} if i == k % cycle else {colour}
                        self.assertEqual(g[(0, 2 + i)], (text[i], want), f"frame {k} cell {i}")

    def test_one_cell_sweep_is_lit_then_dark_for_two_frames(self):
        rows = [[("█", "teal ~sweep")]]
        state = State()
        for tick, colour in enumerate(({"sky", "bold"}, {"teal"}, {"teal"}, {"sky", "bold"})):
            with self.subTest(tick=tick):
                frame = motion_frame(rows, (tick + 0.5) / FPS, state)
                self.assertEqual(grid(frame)[(0, 0)], ("█", colour))

    def test_frame_cells_redraws_one_cell_sweep_only_when_it_changes(self):
        tagged = motion_cells([[('█', 'teal ~sweep')]])
        state = State()
        for tick, expected in enumerate(([(0, 0, '█', 'sky bold')], [(0, 0, '█', 'teal')], [],
                                         [(0, 0, '█', 'sky bold')])):
            with self.subTest(tick=tick):
                self.assertEqual(motion_frame_cells(tagged, (tick + 0.5) / FPS, state), expected)

    def test_arrived_flashes_only_ids_above_the_previous_max(self):
        state = State()
        self.assertEqual(state.arrived(mail_snapshot(), {"alpha": 40}, 100.0), {("alpha", 41)})

    def test_nothing_flashes_on_the_first_refresh(self):
        state = State()
        self.assertEqual(state.arrived(mail_snapshot(), {}, 100.0), set())
        rows = [[("log", "blue ~flash:alpha:41")]]
        self.assertEqual(grid(self.frame_at(rows, 100.5, state)), grid(motion_strip(rows)))

    def flash_colour(self, rows, t, state):
        return grid(motion_frame(rows, t, state))[(0, 0)][1]

    def test_flash_colour_and_expiry(self):
        for refresh in (False, True):
            with self.subTest(refresh=refresh):
                state = State()
                state.arrived(mail_snapshot(), {"alpha": 40}, 100.0)
                rows = [[("log", "blue ~flash:alpha:41")]]
                self.assertEqual(self.flash_colour(rows, 100.0, state), {"amber", "bold"})
                if refresh:
                    self.assertEqual(state.arrived(mail_snapshot(), {"alpha": 41}, 100.5), {("alpha", 41)})
                self.assertEqual(self.flash_colour(rows, 100.0 + self.FLASH_S - 0.1, state), {"amber", "bold"})
                self.assertEqual(self.flash_colour(rows, 100.0 + self.FLASH_S + 0.1, state), {"blue"})
                if refresh:
                    self.assertEqual(state.arrived(mail_snapshot(), {"alpha": 41}, 100.0 + self.FLASH_S + 0.1), set())

    def test_flash_holds_back_pulse_while_lit_and_pulse_resumes_after(self):
        state = State()
        state.arrived(mail_snapshot(), {"alpha": 40}, 0.0)
        rows = [[("●", "green ~pulse ~flash:alpha:41")]]
        steps = [k * self.PULSE_S / FPS for k in range(FPS)]
        for t in steps:
            self.assertEqual(self.flash_colour(rows, t, state), {"amber", "bold"}, t)
        after = math.ceil(self.FLASH_S / self.PULSE_S + 1) * self.PULSE_S
        self.assertEqual(self.flash_colour(rows, after, state), {"green"})
        shades = set().union(*(self.flash_colour(rows, after + t, state) for t in steps))
        self.assertEqual(shades, PULSE_SHADES)

    def ease_frames(self, before, after, state=None, t0=0.0):
        """Retarget from `before` to `after` and return the easing frames."""
        state = State() if state is None else state
        state.retarget(motion_cells(before))
        motion_frame(before, t0, state)
        state.retarget(motion_cells(after))
        return [motion_frame(after, t0 + k / FPS, state) for k in range(self.EASE_FRAMES + 1)]

    def test_flash_and_ease_on_one_segment_ease_the_number_in_amber_bold(self):
        key = "~ease:focus:alpha/a:ctx:n"
        state = State()
        state.arrived(mail_snapshot(), {"alpha": 40}, 0.0)
        before = [[(" 20%", f"green bold {key}")]]
        after = [[(" 60%", f"salmon bold {key} ~flash:alpha:41")]]
        frames = self.ease_frames(before, after, state)
        self.assertEqual([gauge(f, 0, 4)[0] for f in frames], [" 20%", " 30%", " 40%", " 50%", " 60%"])
        for f in frames:
            self.assertEqual(set(gauge(f, 0, 4)[1]), {frozenset({"amber", "bold"})})
        settled = motion_frame(after, self.FLASH_S + 1.0, state)
        self.assertEqual(gauge(settled, 0, 4), (" 60%", [frozenset({"salmon", "bold"})] * 4))

    def test_a_gauge_eases_over_ease_frames_in_the_target_colours(self):
        key = f"~ease:{CTX_KEY}"

        def pips(text, colours):
            return [{"salmon"} if ch == "▰" else {"faint"} for ch in text] == colours

        def bar(text, colours):
            inner = [colour for ch, colour in zip(text[1:-1], colours[1:-1]) if ch != " "]
            return (colours[0], colours[-1]) == ({"faint"}, {"faint"}) and all(c == {"amber"} for c in inner)

        def number(text, colours):
            return set(colours) == {frozenset({"salmon", "bold"})}

        cases = (("pips", [[("ctx ", None), ("▰", f"green {key}"), ("▱▱▱▱▱", f"faint {key}"), (" 9%", None)]],
                  [[("ctx ", None), ("▰▰▰▰▰", f"salmon {key}"), ("▱", f"faint {key}"), (" 9%", None)]],
                  (4, 6), ["▰▱▱▱▱▱", "▰▰▱▱▱▱", "▰▰▰▱▱▱", "▰▰▰▰▱▱", "▰▰▰▰▰▱"], pips),
                 ("eighth bar",
                  [[("▕", f"faint {key}"), ("▌", f"green {key}"), ("     ", f"faint {key}"), ("▏", f"faint {key}")]],
                  [[("▕", f"faint {key}"), ("████▌", f"amber {key}"), (" ", f"faint {key}"), ("▏", f"faint {key}")]],
                  (0, 8), ["▕▌     ▏", "▕█▌    ▏", "▕██▌   ▏", "▕███▌  ▏", "▕████▌ ▏"], bar),
                 # A number eases right-aligned to the target's width: the frames stay 8 cells wide.
                 ("number", [[("ctx ", None), ("5%", f"green {key}:n")]],
                  [[("ctx ", None), (" 45%", f"salmon bold {key}:n")]],
                  (4, 4), ["  5%", " 15%", " 25%", " 35%", " 45%"], number))
        for name, before, after, (x0, width), texts, coloured in cases:
            with self.subTest(name):
                frames = self.ease_frames(before, after)
                self.assertEqual([gauge(f, x0, width)[0] for f in frames], texts)
                for f in frames:
                    self.assertTrue(coloured(*gauge(f, x0, width)), gauge(f, x0, width))
                    if name == "number":
                        self.assertEqual(len(grid(f)), 8)

    def test_a_gauge_stays_at_its_target_after_ease_frames(self):
        key = f"~ease:{CTX_KEY}:n"
        state = State()
        frames = self.ease_frames([[(" 20%", f"green {key}")]], [[(" 60%", f"amber {key}")]], state)
        later = motion_frame([[(" 60%", f"amber {key}")]], (self.EASE_FRAMES + 3) / FPS, state)
        self.assertEqual(gauge(frames[-1], 0, 4)[0], " 60%")
        self.assertEqual(gauge(later, 0, 4)[0], " 60%")

    def test_a_new_key_shows_its_target_at_once(self):
        state = State()
        state.retarget(motion_cells([[("other", "green ~ease:builds:codeteam:budget")]]))
        rows = [[("ctx ", None), ("▰▰▰▰▰", f"salmon ~ease:{CTX_KEY}"), ("▱", f"faint ~ease:{CTX_KEY}")]]
        state.retarget(motion_cells(rows))
        self.assertEqual(grid(motion_frame(rows, 0.0, state)), grid(motion_strip(rows)))

    def test_frame_cells_draws_only_the_cells_whose_style_changed(self):
        rows = [[("ab ", None), ("●", "green ~pulse"), (" ", None), ("████", "teal ~sweep"), (" end", "dim")],
                [("agent ", None), ("━━━━━━", "blue ~flow"), (" ok", None)]]
        cells = motion_cells(rows)
        state = State()
        state.retarget(cells)
        fps, t0 = FPS, 50.0
        screen = grid(motion_frame(rows, t0, state))

        def draw(t):
            drawn = motion_frame_cells(cells, t, state)
            before = dict(screen)
            for y, x, text, colour in drawn:
                for i, ch in enumerate(text):
                    screen[(y, x + i)] = (ch, words(colour))
            return {(y, x + i) for y, x, text, _ in drawn for i in range(len(text))}, before

        # The still screen, with sweep and flow heads and the pulse shade applied below.
        still = grid([[("ab ", None), ("●", "green"), (" ", None), ("████", "teal"), (" end", "dim")],
                      [("agent ", None), ("━━━━━━", "blue"), (" ok", None)]])
        shades = {frozenset({shade}) for shade in PULSE_SHADES}

        def expected(tick):
            want = dict(still)
            for y, x0, n, ch in ((0, 5, 4, "█"), (1, 6, 6, "━")):
                if tick % (n + 2) < n:
                    want[(y, x0 + tick % (n + 2))] = (ch, frozenset({"sky", "bold"}))
            self.assertIn(screen[(0, 3)][1], shades)
            want[(0, 3)] = ("●", screen[(0, 3)][1])
            return want

        draw(t0 + 0.1 / fps)
        self.assertEqual(motion_frame_cells(cells, t0 + 0.1 / fps, state), [])
        for k in range(1, 3 * fps):
            t = t0 + (k + 0.1) / fps
            drawn, before = draw(t)
            want = expected(round(t0 * fps) + k)
            self.assertEqual(screen, want, f"frame {k}")
            self.assertEqual(drawn, changed(before, want), f"frame {k}")

