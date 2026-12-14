"""codeteam v2 unit tests: `codeteam2 status`."""
from dan.testing.commands import commands
from dan.testing import scheduler as loop
import unittest
from types import SimpleNamespace

import pytest
from dan.testing.scheduler import FakeStore  # noqa: E402

from conftest import (  # noqa: E402
    FakeHerdr,
    FakeTeam,
    _halt_team,
    integration_only,
    make_runtime,
)


class CliStatusTests(unittest.TestCase):
    """Status shows valid heartbeats and notes holds only for running sessions; state can be stale while down."""

    def setUp(self):
        self.team = FakeTeam(loop.root, ["a", "b"])
        self.team.halted = lambda: False
        self.store = FakeStore()
        self.rt = make_runtime(self.team, log=lambda *_: None, herdr=FakeHerdr({"a": "absent", "b": "idle"}),
                          store=self.store)

    @integration_only
    def test_status_restart_pending(self):
        import contextlib
        import io
        from unittest.mock import patch

        from codeteam2 import cli

        team, _ = _halt_team(loop.root / "team", False)
        team.save_state({"alpha": {"restart_pending": True}, "beta": {}})
        self.store.add("general", "Orc", "NOTE", "Coord-alpha", "alpha", "existing")
        before = len(self.store.rows)
        herdr = FakeHerdr({})
        out = io.StringIO()
        with patch("codeteam2.cli.Runtime", side_effect=lambda team, log: make_runtime(
                team, log=log, herdr=herdr, store=self.store)), contextlib.redirect_stdout(out):
            cli.main(["status", team.manifest])
        lines = out.getvalue().splitlines()
        self.assertIn("restart pending", next(line for line in lines if "Coord-alpha " in line))
        self.assertNotIn("restart pending", next(line for line in lines if "Coord-beta " in line))
        self.assertEqual(len(self.store.rows), before)

    def test_status_heartbeat_invalid_is_absent(self):
        import contextlib
        import io

        from dan.cli.cmd_status import cmd_status
        heartbeat = self.team.dir / "heartbeat"
        for name, content in (("empty", ""), ("whitespace", " \t\n"),
                              ("garbage", "12ab\n"), ("unreadable", None)):
            with self.subTest(name=name):
                if content is None:
                    loop.files.remove(heartbeat, missing_ok=True)
                    loop.files.ensure_folder(heartbeat)
                else:
                    loop.files.write_text(heartbeat, content)
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    try:
                        cmd_status(commands(), self.team, self.rt, SimpleNamespace())
                    except (ValueError, OSError) as e:
                        self.fail(f"cmd_status raised {type(e).__name__}: {e}")
                self.assertNotIn("(beat ", out.getvalue().splitlines()[0])

    def test_status_heartbeat_valid_is_shown(self):
        import contextlib
        import io

        from dan.cli.cmd_status import cmd_status
        loop.files.write_text(self.team.dir / "heartbeat", str(int(loop.clock.now()) - 5))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cmd_status(commands(), self.team, self.rt, SimpleNamespace())
        self.assertRegex(out.getvalue().splitlines()[0], r"\(beat \d+s ago\)")

    def test_status_shows_no_hold_for_a_session_not_running(self):
        import contextlib
        import io

        from dan.cli.cmd_status import cmd_status
        t = loop.clock.now()
        rec = {"view": "request-lead", "view_since": t - 120, "draft_since": t - 120}
        self.team.state = {"a": dict(rec), "b": dict(rec)}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cmd_status(commands(), self.team, self.rt, SimpleNamespace())
        lines = {k: next(x for x in out.getvalue().splitlines() if f"Coord-{k} " in x) for k in ("a", "b")}
        # the running session with the same record shows both notes: the gate, not a missing feature
        self.assertIn("TYPING", lines["b"])
        self.assertIn("VIEW", lines["b"])
        self.assertNotIn("TYPING", lines["a"])
        self.assertNotIn("VIEW", lines["a"])

    def test_status_shows_permission_prompt_for_a_running_session(self):
        import contextlib
        import io

        from dan.cli.cmd_status import cmd_status

        now = loop.clock.now()
        self.team.state = {k: {"prompt_first_seen": now - 300, "prompt_since": now - 30} for k in ("a", "b")}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cmd_status(commands(), self.team, self.rt, SimpleNamespace())
        lines = {k: next(x for x in out.getvalue().splitlines() if f"Coord-{k} " in x) for k in ("a", "b")}
        self.assertIn("permission prompt 5m", lines["b"])
        self.assertNotIn("permission prompt", lines["a"])
        self.assertNotIn("TYPING", lines["a"])
        self.assertNotIn("TYPING", lines["b"])


@pytest.mark.parametrize("herdr_status, owner, expected_status, expected_note", [
    ("idle", "unknown owner: 84557", "unknown", "unknown owner: 84557"),
    ("absent", "unknown owner: 84557", "absent", ""),
    ("idle", None, "idle", ""),
])
def test_cmd_status_unknown_owner(tmp_path, monkeypatch, capsys, herdr_status, owner, expected_status, expected_note):
    from dan.cli.cmd_status import cmd_status

    loop.clock.wall_ns = 1000 * 10**9
    team = FakeTeam(tmp_path, ["a"])
    team.halted = lambda: False
    team.state = {"a": {"unknown_owner": owner}}
    store = FakeStore()
    rt = make_runtime(team, log=lambda *_: None, herdr=FakeHerdr({"a": herdr_status}), store=store)
    cmd_status(commands(), team, rt, SimpleNamespace())
    line = next(line for line in capsys.readouterr().out.splitlines() if "Coord-a " in line)
    assert line[25:34].strip() == expected_status
    assert ("unknown owner: 84557" in line) == bool(expected_note)
