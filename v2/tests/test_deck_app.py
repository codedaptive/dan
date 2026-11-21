"""Tests for codeteam2.deck.app: `deck --json` and `deck --pane` through cli.main (herdr faked: a workspace created, a
running pane reused, herdr's errors printed), `deck --web` handing its options to serve, _parse's defaults, and
--no-motion with the environment switches that turn motion off.
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.herdr import HerdrError  # noqa: E402
from deck_support import NOW, FakeDeckHerdr  # noqa: E402


class AppTests(unittest.TestCase):
    """app.py and the hook-in in cli.main."""

    def run_main(self, *argv):
        from codeteam2.cli import main
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_json_prints_the_collected_snapshot_before_any_team_is_built(self):
        snap = {"version": 1, "at": NOW, "teams": []}
        with patch("codeteam2.cli.Team") as team, \
                patch("codeteam2.deck.collect.collect", return_value=snap) as collect:
            code, out, _ = self.run_main("deck", "--json", "x")
        self.assertEqual(code, 0)
        collect.assert_called_once()
        self.assertEqual(tuple(collect.call_args.args[0]), ("x",))
        self.assertEqual(json.loads(out), snap)
        team.assert_not_called()

    def test_pane(self):
        from codeteam2.team import CODETEAM2
        everything = {("workspace", "list"), ("workspace", "create"), ("pane", "list"), ("pane", "rename"),
                      ("pane", "run")}
        # (case, argv after `deck --pane`, FakeDeckHerdr(workspaces, panes, fail), exit code, words stdout carries,
        # words stdout or stderr carries, words neither carries, herdr verbs called exactly (None: not checked),
        # verbs never called, herdr calls made)
        rows = [
            ("creates the workspace and runs the deck", ["moot", "tessera"],
             ([{"workspace_id": "w1", "label": "tessa"}],
              [{"pane_id": "p1", "workspace_id": "w1", "label": "tessa-orc"}], None),
             0, (), (), (), everything, set(),
             [("pane", "rename", "p2", "deck"), ("pane", "run", "p2", f"{CODETEAM2} deck moot tessera")]),
            ("reuses a running deck pane", [],
             ([{"workspace_id": "w9", "label": "deck"}], [{"pane_id": "p5", "workspace_id": "w9", "label": "deck"}],
              None),
             0, ("deck already running in pane p5",), (), (), None,
             {("pane", "run"), ("pane", "rename"), ("workspace", "create")}, []),
            ("herdr fails", [], ([], [], HerdrError("exit", "boom")), 1, (), ("herdr:", "boom"), (), None, set(), []),
            ("herdr times out", [], ([], [], subprocess.TimeoutExpired(["herdr", "workspace", "list"], 10)),
             1, (), ("herdr:",), ("Traceback",), None, set(), []),
            ("herdr is not installed", [], ([], [], FileNotFoundError(2, "No such file or directory", "herdr")),
             1, (), ("herdr:",), ("Traceback",), None, set(), []),
        ]
        for case, argv, (workspaces, panes, fail), code, prints, says, lacks, verbs, never, calls in rows:
            with self.subTest(case):
                fake = FakeDeckHerdr(workspaces, panes, fail=fail)
                with patch("codeteam2.deck.app.Herdr", return_value=fake):
                    try:
                        got, out, err = self.run_main("deck", "--pane", *argv)
                    except Exception as e:
                        self.fail(f"--pane let {type(e).__name__} escape instead of printing it: {e}")
                self.assertEqual(got, code)
                for word in prints:
                    self.assertIn(word, out)
                for word in says:
                    self.assertIn(word, out + err)
                for word in lacks:
                    self.assertNotIn(word, out + err)
                if verbs is not None:
                    self.assertEqual(fake.verbs(), verbs)
                self.assertFalse(never & fake.verbs())
                for made in calls:
                    self.assertIn(made, fake.calls)

    def test_main_web_passes_options_and_returns_serve_result(self):
        from codeteam2.deck.app import main
        from codeteam2.deck.server import serve as serve_module

        with patch.object(serve_module, "serve", return_value=17) as serve:
            self.assertEqual(main(["--web", "alpha", "--port", "9000", "--no-motion"]), 17)
        serve.assert_called_once_with(["alpha"], port=9000, interval=2.0, thresholds=None, motion_on=False)

    def test_parse_web_default_port(self):
        from codeteam2.deck.app import _parse

        args = _parse(["--web"])
        self.assertTrue(args.web)
        self.assertEqual(args.port, 8770)


class MotionAppTests(unittest.TestCase):
    """app.py: --no-motion, --pane passing it on, and the environment turning motion off."""

    def main(self, argv, env):
        """app.main(argv) under env (NO_MOTION and TERM unset unless given) with curses.wrapper faked; the
        wrapper's call."""
        from codeteam2.deck import app
        with patch.dict(os.environ, env), patch("curses.wrapper") as wrapper, \
                contextlib.redirect_stderr(io.StringIO()):
            for name in {"NO_MOTION", "TERM"} - env.keys():
                os.environ.pop(name, None)
            try:
                app.main(argv)
            except SystemExit as e:
                self.fail(f"deck {' '.join(argv)} exited at parse: {e}")
        return wrapper.call_args

    def motion_on(self, argv, env):
        call = self.main(argv, env)
        return call.kwargs.get("motion_on", call.args[-1])

    def test_no_motion_parses(self):
        from codeteam2.deck import app
        with contextlib.redirect_stderr(io.StringIO()):
            try:
                self.assertTrue(app._parse(["--no-motion", "moot"]).no_motion)
                self.assertFalse(app._parse(["moot"]).no_motion)
            except SystemExit as e:
                self.fail(f"--no-motion did not parse: {e}")

    def test_pane_passes_no_motion_to_the_deck_it_runs(self):
        from codeteam2.deck import app
        from codeteam2.team import CODETEAM2
        fake = FakeDeckHerdr([{"workspace_id": "w1", "label": "tessa"}],
                             [{"pane_id": "p1", "workspace_id": "w1", "label": "tessa-orc"}])
        with patch("codeteam2.deck.app.Herdr", return_value=fake), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                self.assertEqual(app.main(["--pane", "--no-motion", "moot"]), 0)
            except SystemExit as e:
                self.fail(f"--pane --no-motion exited at parse: {e}")
        runs = [call for call in fake.calls if call[:2] == ("pane", "run")]
        self.assertEqual(len(runs), 1, fake.calls)
        command = runs[0][3]
        self.assertTrue(command.startswith(f"{CODETEAM2} deck "), command)
        self.assertIn("--no-motion", command.split())
        self.assertIn("moot", command.split())

    def test_motion_is_on_unless_the_flag_no_motion_or_a_dumb_terminal_turns_it_off(self):
        for argv, env, on in (([], {"TERM": "xterm-256color"}, True),
                              (["--no-motion"], {"TERM": "xterm-256color"}, False),
                              ([], {"NO_MOTION": "1", "TERM": "xterm-256color"}, False),
                              ([], {"TERM": "dumb"}, False)):
            with self.subTest(argv=argv, env=env):
                self.assertIs(self.motion_on(argv, env), on)


if __name__ == "__main__":
    unittest.main()
