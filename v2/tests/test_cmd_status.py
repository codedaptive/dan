# codechi:test rit
"""codeteam v2 unit tests: `codeteam2 status`."""
from dan.testing.commands import commands
from dan.testing import scheduler as loop
import unittest
from types import SimpleNamespace

import pytest
from dan.testing.scheduler import FakeStore  # noqa: E402
from dan.testing.scheduler_put_seat import put_seat

from loop_support import (  # noqa: E402
    FakeHerdr,
    FakeTeam,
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

    def test_status_restart_pending(self):
        import contextlib
        import io
        from dan.cli.cmd_status import cmd_status

        self.team.save_state({"a": {"restart_pending": True}, "b": {}})
        self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "existing")
        before = len(self.store.rows)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cmd_status(commands(), self.team, self.rt, SimpleNamespace())
        lines = out.getvalue().splitlines()
        self.assertIn("restart pending", next(line for line in lines if "Coord-a " in line))
        self.assertNotIn("restart pending", next(line for line in lines if "Coord-b " in line))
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
        self.rt.terminals.report(put_seat(self.rt, self.team.session("b"), "b"), "idle")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cmd_status(commands(), self.team, self.rt, SimpleNamespace())
        lines = {k: next(x for x in out.getvalue().splitlines() if f"Coord-{k} " in x) for k in ("a", "b")}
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
        self.rt.terminals.report(put_seat(self.rt, self.team.session("b"), "b"), "idle")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cmd_status(commands(), self.team, self.rt, SimpleNamespace())
        lines = {k: next(x for x in out.getvalue().splitlines() if f"Coord-{k} " in x) for k in ("a", "b")}
        self.assertIn("permission prompt 5m", lines["b"])
        self.assertNotIn("permission prompt", lines["a"])
        self.assertNotIn("TYPING", lines["a"])
        self.assertNotIn("TYPING", lines["b"])


@pytest.mark.parametrize("status, expected_status", [(None, "unknown"), ("idle", "idle"), ("absent", "absent")])
def test_cmd_status_unknown_owner(tmp_path, capsys, status, expected_status):
    from dan.cli.cmd_status import cmd_status

    loop.clock.wall_ns = 1000 * 10**9
    team = FakeTeam(tmp_path, ["a"])
    team.halted = lambda: False
    team.state = {"a": {"unknown_owner": "unknown owner: 84557"}}
    rt = make_runtime(team, log=lambda *_: None, herdr=FakeHerdr({"a": "working"}), store=FakeStore())
    address = put_seat(rt, team.session("a"), "a")
    if status == "absent":
        rt.terminals.exit(address, 0)
        rt.terminals.run("a", str(tmp_path), ["bash"], labels={"dan.team": team.product, "dan.seat": "a"})
    elif status:
        rt.terminals.report(address, status)
    cmd_status(commands(), team, rt, SimpleNamespace())
    line = next(line for line in capsys.readouterr().out.splitlines() if "Coord-a " in line)
    assert line[25:34].strip() == expected_status
    assert "unknown owner: 84557" not in line
