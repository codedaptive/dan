"""codeteam v2 unit tests of screen and patrol, which have no test file of their own."""
import tempfile
import unittest
import pytest
from pathlib import Path
from types import SimpleNamespace

from conftest import SCREEN_EMPTY, SCREEN_MAIN_VIEW, SCREEN_SUBAGENT_VIEW, SCREEN_SUGGESTION, SCREEN_TYPED  # noqa: E402


class ScreenTests:
    __test__ = True

    def test_draft(self):
        from codeteam2 import screen
        assert screen.draft(SCREEN_SUGGESTION) == ""           # Claude Code's faint suggestion
        assert screen.draft(SCREEN_EMPTY) == ""
        assert screen.draft(SCREEN_TYPED) == "please also check the"
        assert screen.draft("no input box here\n") is None
        two = SCREEN_TYPED.replace("please also check the\x1b[0m\n",
                                   "first line\x1b[0m\n  second line\x1b[0m\n")
        assert screen.draft(two) == "first line second line"

    @pytest.mark.parametrize("text, expected", [
        ("⏺ done\n  ⎿  API Error: 529 Overloaded\n", "⎿  API Error: 529 Overloaded"),
        ("⏺ We talked about a 429 earlier.\n", None),
        ("API error · retrying in 2h · attempt 1/300", None),
    ])
    def test_api_error(self, text, expected):
        from codeteam2.screen import api_error
        assert api_error(text) == expected

    @pytest.mark.parametrize("text, expected", [
        (" API error · retrying in 2h · attempt 1/300 \n────\n❯ \n────\nstatus", "API error · retrying in 2h · attempt 1/300"),
        ("RETRYING IN 2H · ATTEMPT 1/300\n────\n❯ \n────", "RETRYING IN 2H · ATTEMPT 1/300"),
        ("retrying in 1h 59m · attempt 2/300\n────\n❯ \n────", "retrying in 1h 59m · attempt 2/300"),
        ("retrying in 2h\n────\n❯ \n────", None),
        ("nothing\n────\n❯ \n────", None),
        ("retrying in 2h · attempt 1/300\n" + "other\n" * 15 + "────\n❯ \n────", None),
        ("\x1b[31mretrying in 2h · attempt 1/300\x1b[0m\n────\n❯ \n────", "retrying in 2h · attempt 1/300"),
        ("retrying in 2h · attempt 1/300\nretrying in 1h · attempt 2/300\n────\n❯ \n────", "retrying in 1h · attempt 2/300"),
        ("retrying in 2h · attempt 1/300\nanswer\nworking\n────\n❯ \n────", None),
        ("retrying in 2h · attempt 1/300", None),
    ])
    def test_retry_line(self, text, expected):
        from codeteam2.screen import retry_line
        assert retry_line(text) == expected

    @pytest.mark.parametrize("text, expected", [
        ("prompt\n\x1b[32m-- INSERT --\x1b[0m", True),
        ("prompt", False),
        ("-- INSERT --\n" + "other\n" * 15, False),
    ])
    def test_insert_mode(self, text, expected):
        from codeteam2.screen import insert_mode
        assert insert_mode(text) is expected

    def test_agent_view(self):
        from codeteam2 import screen
        assert screen.agent_view(SCREEN_SUBAGENT_VIEW) == "request-lead"
        assert screen.agent_view(SCREEN_MAIN_VIEW) is None
        assert screen.agent_view(SCREEN_SUGGESTION) is None           # no agent list, a faint suggestion
        assert screen.agent_view(SCREEN_TYPED) is None
        # No agent list: Claude Code's faint `Message @<name>…` placeholder alone says whose view it is.
        faint = SCREEN_SUGGESTION.replace("Smoke task 4", "Message @kong…")
        assert screen.agent_view(faint) == "kong"
        # The same words at normal intensity are a person's draft, not a view.
        typed = SCREEN_SUGGESTION.replace("\x1b[2mSmoke task 4", "Message @kong…")
        assert screen.agent_view(typed) is None

    def test_view_key(self):
        """The next key back to `main` through the agent list: down from the box, up from any other row, enter
        on `main`; None with no `main` row to walk to."""
        from codeteam2 import screen
        rows = [("keyboard in the box", SCREEN_SUBAGENT_VIEW, "down"),
                ("on request-lead", SCREEN_SUBAGENT_VIEW.replace("  ⏺ request-lead", "❯ ⏺ request-lead"), "up"),
                ("on a child row", SCREEN_SUBAGENT_VIEW.replace("  └ ◯ change-reviewer", "❯ └ ◯ change-reviewer"),
                 "up"),
                ("on main", SCREEN_SUBAGENT_VIEW.replace("  ◯ main", "❯ ◯ main"), "enter"),
                ("no main row", SCREEN_SUBAGENT_VIEW.replace("  ◯ main", "  ◯ scout"), None),
                ("no agent list", SCREEN_SUGGESTION, None),
                ("a main bullet above the box", "⏺ main is green\n" + SCREEN_SUGGESTION, None)]
        for name, text, key in rows:
            assert screen.view_key(text) == key, name


class PatrolTests(unittest.TestCase):
    def test_only_new_findings(self):
        from codeteam2 import patrol
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "patrol.json"
            self.assertEqual(patrol.record(p, ["x: DEAD LEAD on r1"], 1), ["x: DEAD LEAD on r1"])
            self.assertEqual(patrol.record(p, ["x: DEAD LEAD on r1", "y: SERIAL"], 2), ["y: SERIAL"])
            self.assertEqual(patrol.latest(p), (2, ["x: DEAD LEAD on r1", "y: SERIAL"]))

    def test_a_parked_flag_names_the_wait_form_the_team_reads(self):
        """lane_work skips a waiting row by its stage words only on a landing team, and elsewhere by an awaited feature
        the stage names, so the parked flag gives the form that works on this team (Orc-Tessera #4346, D482)."""
        from unittest import mock
        from codeteam2 import patrol
        from codeteam2.team import v1
        with tempfile.TemporaryDirectory() as d:
            def parked(land):
                t = SimpleNamespace(root=Path(d), m={"land": {"enabled": True}} if land else {})
                team = SimpleNamespace(t=t, team_json=lambda: {"lanes": {"alpha": {}}}, manifest="/m.toml",
                                       held=lambda k: False)
                store = SimpleNamespace(pending=lambda held: [])
                with mock.patch.object(v1, "lane_work", return_value=([["r", "x", "-"]], [], [], 2, [])), \
                        mock.patch.object(v1, "branch_leftovers", return_value=([], [], [], 0, 0, 0)):
                    return [f for f in patrol.findings(team, {}, {}, store, now=1000.0) if "past queued" in f]
            lands, does_not = parked(True), parked(False)
        self.assertEqual((len(lands), len(does_not)), (1, 1))
        self.assertIn('stage it "waits for <what>"', lands[0])
        self.assertIn('await its feature and stage it "waiting <feature>"', does_not[0])
        self.assertIn("a running lead's row names its tree", does_not[0])


class TaskListFocusTests(unittest.TestCase):
    """The background-tasks list's selected row ("❯ ⏺ main") is not the input box (tessera parity, 2026-11-05)."""

    def test_selected_task_row_is_not_a_draft(self):
        from codeteam2 import screen
        rule = "\x1b[0m\x1b[38;2;136;136;136m" + "─" * 40 + "\x1b[0m"
        box = "\x1b[0m\x1b[38;2;153;153;153m❯\xa0\x1b[0m\x1b[2mPress up to edit queued messages\x1b[0m"
        focused = "\n".join([rule, box, rule, "  -- INSERT -- ↑/↓ to select", "", "\x1b[0m\x1b[1m❯ ⏺ main\x1b[0m",
                             "  ◯ request-lead  lead   4h"])
        self.assertEqual(screen.draft(focused), "")
        self.assertTrue(screen.task_list_focused(focused))
        self.assertIsNone(screen.agent_view(focused))
        normal = focused.replace("\x1b[1m❯ ⏺ main", "  ⏺ main")
        self.assertFalse(screen.task_list_focused(normal))
        self.assertEqual(screen.draft(normal.replace("\x1b[2mPress up to edit queued messages", "hi")), "hi")


if __name__ == "__main__":
    unittest.main()
