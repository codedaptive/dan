"""codeteam v2 unit tests: `codeteam2 drop`."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from conftest import FakeHerdr, FakeTeam  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402
from codeteam2.store import Store  # noqa: E402


class CliDropTests(unittest.TestCase):
    """`codeteam2 drop`: one line per id, a non-zero exit when any id was not dropped, and a dropped message
    that was awaiting its turn leaves the session's state so the loop does not put it back."""

    def setUp(self):
        import copy
        self.d = tempfile.TemporaryDirectory()
        self.team = FakeTeam(self.d.name, ["a", "b"])
        # cmd_drop must save what it changes: what it reads is a copy
        self.team.load_state = lambda: copy.deepcopy(self.team.state)
        self.store = Store(Path(self.d.name) / "m.db")
        self.rt = Runtime(self.team, log=lambda *_: None, herdr=FakeHerdr({"a": "idle", "b": "working"}),
                          store=self.store)

    def tearDown(self):
        self.store.db.close()
        self.d.cleanup()

    def drop(self, *ids):
        import contextlib
        import io
        from codeteam2.cli import cmd_drop
        out, code = io.StringIO(), None
        with contextlib.redirect_stdout(out):
            try:
                cmd_drop(self.team, self.rt, SimpleNamespace(ids=[f"#{i}" for i in ids], note=""))
            except SystemExit as e:
                code = e.code
        return out.getvalue(), code

    def test_reports_each_id_and_fails_when_one_is_not_dropped(self):
        q = self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "waiting")
        dl = self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "taken")
        self.store.mark(dl, "delivered")
        out, code = self.drop(q, dl)
        self.assertNotIn(code, (None, 0), out)
        lines = out.splitlines()
        self.assertEqual(len([ln for ln in lines if f"#{q}" in ln]), 1, out)
        dl_lines = [ln for ln in lines if f"#{dl}" in ln]
        self.assertEqual(len(dl_lines), 1, out)
        self.assertRegex(dl_lines[0], r"(?i)\bnot\b|delivered|cannot|can't", out)
        self.assertEqual(self.store.get(q)["state"], "dropped")
        self.assertEqual(self.store.get(dl)["state"], "delivered")

    def test_awaiting_message_leaves_the_session_state(self):
        aw = self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "prompted, no turn yet")
        self.store.mark(aw, "delivered")
        self.team.state = {"a": {"last_mids": [aw], "awaiting_turn": True}}
        out, code = self.drop(aw)
        self.assertIn(code, (None, 0), out)
        self.assertEqual(self.store.get(aw)["state"], "dropped")
        self.assertEqual(self.team.state["a"]["last_mids"], [])
        self.assertFalse(self.team.state["a"]["awaiting_turn"])

    def test_repeated_id_is_dropped_once(self):
        q = self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "waiting")
        out, code = self.drop(q, q)
        self.assertIn(code, (None, 0), out)
        self.assertEqual(self.store.get(q)["state"], "dropped")
        lines = [ln for ln in out.splitlines() if f"#{q}" in ln]
        self.assertTrue(lines, out)
        self.assertTrue(all("dropped (kept on record" in ln for ln in lines), out)
