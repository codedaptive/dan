"""codeteam v2 unit tests: `codeteam2 await`."""
import json
import tempfile
import unittest
from pathlib import Path

from conftest import FakeHerdr, FakeTeam, integration_only  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402
from codeteam2.store import Store  # noqa: E402


class CliAwaitTests(unittest.TestCase):
    """`codeteam2 await MANIFEST LANE FEATURE` records the wait as v1's cmd_await does: the lane must be in
    team.json, the feature goes through check_feature, and the lane's awaits file is sorted and de-duplicated.
    `codeteam2 await MANIFEST NAME` is watch's one-name form."""

    MANIFEST = "/m.toml"

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        root = Path(self.d.name)
        self.team = FakeTeam(self.d.name, ["a", "b"])
        # v1's load_team reads team.json; v1's await_file reads t.ledger(lane) / "awaits.txt"
        (root / "team.json").write_text(json.dumps({"lanes": {"a": {}, "b": {}}}))
        self.team.t.team_file = root / "team.json"
        self.team.t.ledger = lambda n: root / n / "ledger"
        self.store = Store(root / "m.db")
        self.rt = Runtime(self.team, log=lambda *_: None, herdr=FakeHerdr({"a": "idle", "b": "idle"}),
                          store=self.store)

    def tearDown(self):
        self.store.db.close()
        self.d.cleanup()

    def run_cli(self, *argv):
        """Run codeteam2's main on the fake team and runtime. Returns (stdout, exit code, stderr)."""
        import contextlib
        import io
        from unittest.mock import patch
        from codeteam2.cli import main
        out, err, code = io.StringIO(), io.StringIO(), None
        with patch("codeteam2.cli.Team", return_value=self.team), \
                patch("codeteam2.cli.Runtime", return_value=self.rt), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                main(list(argv))
            except SystemExit as e:
                code = e.code
        return out.getvalue(), code, err.getvalue()

    @integration_only   # runs v1's await for real (three calls, real files): not pure code
    def test_two_name_form_writes_the_awaits_file_sorted_and_without_repeats(self):
        from codeteam2.program import v1
        out, code, err = self.run_cli("await", self.MANIFEST, "a", "feat-b")
        self.assertIn(code, (None, 0), err)
        self.assertEqual(out, "a waits for feature feat-b; you are told when it is pushed\n")
        self.run_cli("await", self.MANIFEST, "a", "feat-a")
        out, code, err = self.run_cli("await", self.MANIFEST, "a", "feat-b")
        self.assertIn(code, (None, 0), err)
        self.assertEqual(v1.await_file(self.team.t, "a").read_text(), "feat-a\nfeat-b\n")

    def test_unknown_lane_is_refused_and_writes_no_awaits_file(self):
        from codeteam2.program import v1
        out, code, err = self.run_cli("await", self.MANIFEST, "zz", "f")
        self.assertIsInstance(code, str, f"exit code {code!r}, stderr: {err}")
        self.assertIn("unknown lane 'zz'", code)
        self.assertFalse(v1.await_file(self.team.t, "zz").exists())

    def test_one_name_form_prints_what_watch_prints_when_mail_is_queued(self):
        mid = self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "waiting")
        watch_out, watch_code, watch_err = self.run_cli("watch", self.MANIFEST, "a", "--now")
        await_out, await_code, await_err = self.run_cli("await", self.MANIFEST, "a", "--now")
        self.assertIn(f"#{mid} NOTE from Orc", watch_out, watch_err)
        self.assertIn(await_code, (None, 0), await_err)
        self.assertEqual(await_out, watch_out)

    def test_one_name_form_says_nothing_waiting_when_no_mail_is_queued(self):
        watch_out, watch_code, watch_err = self.run_cli("watch", self.MANIFEST, "a", "--now")
        await_out, await_code, await_err = self.run_cli("await", self.MANIFEST, "a", "--now")
        self.assertIn("nothing waiting for Coord-a", watch_out, watch_err)
        self.assertIn(await_code, (None, 0), await_err)
        self.assertEqual(await_out, watch_out)
