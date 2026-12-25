# codechi:test rit
"""codeteam v2 unit tests of screen and patrol, which have no test file of their own."""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

import pytest

from loop_support import SCREEN_EMPTY, SCREEN_MAIN_VIEW, SCREEN_SUBAGENT_VIEW, SCREEN_SUGGESTION, SCREEN_TYPED


class ScreenTests:
    __test__ = True

    def test_draft(self):
        from dan.screen import reader as screen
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
        from dan.screen.api_error import api_error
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
        from dan.screen.retry_line import retry_line
        assert retry_line(text) == expected

    @pytest.mark.parametrize("text, expected", [
        ("prompt\n\x1b[32m-- INSERT --\x1b[0m", True),
        ("prompt", False),
        ("-- INSERT --\n" + "other\n" * 15, False),
    ])
    def test_insert_mode(self, text, expected):
        from dan.screen.insert_mode import insert_mode
        assert insert_mode(text) is expected

    def test_agent_view(self):
        from dan.screen import reader as screen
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
        from dan.screen import reader as screen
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
        from dan.patrol.latest import latest
        from dan.patrol.record import record
        from dan.testing.patrol import patrol_inputs

        ports = patrol_inputs("/team")
        p = Path("/team/patrol.json")
        self.assertEqual(record(ports.files, ports.clock, p, ["x: DEAD LEAD on r1"], 1), ["x: DEAD LEAD on r1"])
        self.assertEqual(record(ports.files, ports.clock, p, ["x: DEAD LEAD on r1", "y: SERIAL"], 2), ["y: SERIAL"])
        self.assertEqual(latest(ports.files, p), (2, ["x: DEAD LEAD on r1", "y: SERIAL"]))
        for value in ('[1, 2]', '"text"'):
            with self.subTest(value=value):
                ports.files.write_text(p, value)
                self.assertEqual(record(ports.files, ports.clock, p, ["x: DEAD LEAD on r1"], 3),
                                 ["x: DEAD LEAD on r1"])
                self.assertIsInstance(json.loads(ports.files.read_text(p)), dict)
                self.assertEqual(latest(ports.files, p), (3, ["x: DEAD LEAD on r1"]))
                self.assertEqual(record(ports.files, ports.clock, p, ["x: DEAD LEAD on r1"], 4), [])

    def test_a_parked_flag_names_the_same_wait_form_for_every_team(self):
        from dan.fakes.mailstore import FakeMailStore
        from dan.patrol.findings import findings
        from dan.testing.patrol import patrol_inputs

        def parked(land):
            ports = patrol_inputs("/team")
            ports.ledger.rows["alpha"] = [["r", "x", "-"], ["s", "x", "-"]]
            t = SimpleNamespace(root=Path("/team"), m={"land": {"enabled": True, "v55": True}} if land else {})
            team = SimpleNamespace(t=t, team_json=lambda: {"lanes": {"alpha": {}}}, manifest="/m.toml",
                                   held=lambda k: False)
            lines = findings(ports, team, {}, {}, FakeMailStore(ports.clock), now=1000.0)
            return [line for line in lines if "past queued" in line]

        lands, does_not = parked(True), parked(False)
        self.assertEqual((len(lands), len(does_not)), (1, 1))
        self.assertIn('stage it "waits for <what>"', lands[0])
        self.assertIn('stage it "waits for <what>"', does_not[0])
        self.assertIn("a running lead's row names its tree", does_not[0])


class TaskListFocusTests(unittest.TestCase):
    """The background-tasks list's selected row ("❯ ⏺ main") is not the input box (tessera parity, 2026-11-05)."""

    def test_selected_task_row_is_not_a_draft(self):
        from dan.screen import reader as screen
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
