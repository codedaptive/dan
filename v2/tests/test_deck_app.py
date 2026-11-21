"""Tests for codeteam2.deck.app through cli.main: `deck --json`, the route before any team is built, and `deck --pane`
with herdr faked (a workspace created, a running pane reused, herdr's errors printed).
"""
import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.herdr import HerdrError  # noqa: E402
from deck_support import NOW, FakeDeckHerdr  # noqa: E402


class AppTests(unittest.TestCase):
    """app.py and the hook-in in cli.main: --json, the route before a team is built, and --pane."""

    def run_main(self, *argv):
        from codeteam2.cli import main
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_json_prints_the_collected_snapshot_for_the_named_team(self):
        snap = {"version": 1, "at": NOW, "teams": []}
        with patch("codeteam2.deck.collect.collect", return_value=snap) as collect:
            code, out, _ = self.run_main("deck", "--json", "x")
        self.assertEqual(code, 0)
        collect.assert_called_once()
        self.assertEqual(tuple(collect.call_args.args[0]), ("x",))
        self.assertEqual(json.loads(out), snap)

    def test_deck_is_routed_before_any_team_is_built(self):
        snap = {"version": 1, "at": NOW, "teams": []}
        with patch("codeteam2.cli.Team") as team, patch("codeteam2.deck.collect.collect", return_value=snap):
            self.run_main("deck", "--json", "x")
        team.assert_not_called()

    def test_pane_creates_the_deck_workspace_and_runs_the_deck_in_its_pane(self):
        from codeteam2.team import CODETEAM2
        fake = FakeDeckHerdr([{"workspace_id": "w1", "label": "tessa"}],
                             [{"pane_id": "p1", "workspace_id": "w1", "label": "tessa-orc"}])
        with patch("codeteam2.deck.app.Herdr", return_value=fake):
            code, _, _ = self.run_main("deck", "--pane", "moot", "tessera")
        self.assertEqual(code, 0)
        self.assertEqual(fake.verbs(), {("workspace", "list"), ("workspace", "create"), ("pane", "list"),
                                        ("pane", "rename"), ("pane", "run")})
        self.assertIn(("pane", "rename", "p2", "deck"), fake.calls)
        self.assertIn(("pane", "run", "p2", f"{CODETEAM2} deck moot tessera"), fake.calls)

    def test_pane_reuses_a_running_deck_pane_and_runs_nothing(self):
        fake = FakeDeckHerdr([{"workspace_id": "w9", "label": "deck"}],
                             [{"pane_id": "p5", "workspace_id": "w9", "label": "deck"}])
        with patch("codeteam2.deck.app.Herdr", return_value=fake):
            code, out, _ = self.run_main("deck", "--pane")
        self.assertEqual(code, 0)
        self.assertIn("deck already running in pane p5", out)
        self.assertFalse({("pane", "run"), ("pane", "rename"), ("workspace", "create")} & fake.verbs())

    def test_a_herdr_error_prints_and_returns_1(self):
        fake = FakeDeckHerdr([], [], fail=HerdrError("exit", "boom"))
        with patch("codeteam2.deck.app.Herdr", return_value=fake):
            code, out, err = self.run_main("deck", "--pane")
        self.assertEqual(code, 1)
        self.assertIn("herdr:", out + err)
        self.assertIn("boom", out + err)

    def run_pane_with(self, fake):
        """`deck --pane` with herdr replaced by fake. An error that escapes main is reported as a failed assertion."""
        with patch("codeteam2.deck.app.Herdr", return_value=fake):
            try:
                return self.run_main("deck", "--pane")
            except Exception as e:
                self.fail(f"--pane let {type(e).__name__} escape instead of printing it: {e}")

    def test_pane_prints_a_herdr_timeout_and_returns_1(self):
        fake = FakeDeckHerdr([], [], fail=subprocess.TimeoutExpired(["herdr", "workspace", "list"], 10))
        code, out, err = self.run_pane_with(fake)
        self.assertEqual(code, 1)
        self.assertIn("herdr:", out + err)
        self.assertNotIn("Traceback", out + err)

    def test_pane_prints_a_missing_herdr_binary_and_returns_1(self):
        fake = FakeDeckHerdr([], [], fail=FileNotFoundError(2, "No such file or directory", "herdr"))
        code, out, err = self.run_pane_with(fake)
        self.assertEqual(code, 1)
        self.assertIn("herdr:", out + err)
        self.assertNotIn("Traceback", out + err)


if __name__ == "__main__":
    unittest.main()
