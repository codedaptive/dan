"""codeteam v2 unit tests: `codeteam2 status`."""
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from conftest import FakeHerdr, FakeTeam  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402
from codeteam2.store import Store  # noqa: E402


class CliStatusTests(unittest.TestCase):
    """Status shows valid heartbeats and notes holds only for running sessions; state can be stale while down."""

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.team = FakeTeam(self.d.name, ["a", "b"])
        self.team.halted = lambda: False
        self.store = Store(Path(self.d.name) / "m.db")
        self.rt = Runtime(self.team, log=lambda *_: None, herdr=FakeHerdr({"a": "absent", "b": "idle"}),
                          store=self.store)

    def tearDown(self):
        self.store.db.close()
        self.d.cleanup()

    def test_status_heartbeat_empty_is_absent(self):
        import contextlib
        import io
        from codeteam2.cli import cmd_status
        (self.team.dir / "heartbeat").write_text("")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                cmd_status(self.team, self.rt, SimpleNamespace())
            except (ValueError, OSError) as e:
                self.fail(f"cmd_status raised {type(e).__name__}: {e}")
        self.assertNotIn("(beat ", out.getvalue().splitlines()[0])

    def test_status_heartbeat_whitespace_is_absent(self):
        import contextlib
        import io
        from codeteam2.cli import cmd_status
        (self.team.dir / "heartbeat").write_text(" \t\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                cmd_status(self.team, self.rt, SimpleNamespace())
            except (ValueError, OSError) as e:
                self.fail(f"cmd_status raised {type(e).__name__}: {e}")
        self.assertNotIn("(beat ", out.getvalue().splitlines()[0])

    def test_status_heartbeat_garbage_is_absent(self):
        import contextlib
        import io
        from codeteam2.cli import cmd_status
        (self.team.dir / "heartbeat").write_text("12ab\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                cmd_status(self.team, self.rt, SimpleNamespace())
            except (ValueError, OSError) as e:
                self.fail(f"cmd_status raised {type(e).__name__}: {e}")
        self.assertNotIn("(beat ", out.getvalue().splitlines()[0])

    def test_status_heartbeat_unreadable_is_absent(self):
        import contextlib
        import io
        from codeteam2.cli import cmd_status
        (self.team.dir / "heartbeat").mkdir()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                cmd_status(self.team, self.rt, SimpleNamespace())
            except (ValueError, OSError) as e:
                self.fail(f"cmd_status raised {type(e).__name__}: {e}")
        self.assertNotIn("(beat ", out.getvalue().splitlines()[0])

    def test_status_heartbeat_valid_is_shown(self):
        import contextlib
        import io
        from codeteam2.cli import cmd_status
        (self.team.dir / "heartbeat").write_text(str(int(time.time()) - 5))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cmd_status(self.team, self.rt, SimpleNamespace())
        self.assertRegex(out.getvalue().splitlines()[0], r"\(beat \d+s ago\)")

    def test_status_shows_no_hold_for_a_session_not_running(self):
        import contextlib
        import io
        from codeteam2.cli import cmd_status
        t = time.time()
        rec = {"view": "request-lead", "view_since": t - 120, "draft_since": t - 120}
        self.team.state = {"a": dict(rec), "b": dict(rec)}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cmd_status(self.team, self.rt, SimpleNamespace())
        lines = {k: next(x for x in out.getvalue().splitlines() if f"Coord-{k} " in x) for k in ("a", "b")}
        # the running session with the same record shows both notes: the gate, not a missing feature
        self.assertIn("TYPING", lines["b"])
        self.assertIn("VIEW", lines["b"])
        self.assertNotIn("TYPING", lines["a"])
        self.assertNotIn("VIEW", lines["a"])
