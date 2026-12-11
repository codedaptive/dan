"""Retiring request records handles repeats and unlink races."""
import importlib
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_retire_request")


class FakeTeam:
    wo_file = cl.Team.wo_file

    def __init__(self, root):
        self.dir = root
        self.root = root
        self.repo = root / "repo"
        (root / "wo").mkdir()


class RetireRequestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.team = FakeTeam(Path(self.temp.name))
        self.live = self.team.wo_file("ticket")
        self.retired = self.live.with_suffix(".retired.json")
        self.rec = {"wo": "ticket", "workspace": "ws"}
        self.expected = (b'{\n "wo": "ticket",\n "workspace": "ws",\n'
                         b' "retired": "fixed-time",\n "removed_by": "zit"\n}\n')
        now = patch.object(cl, "now", return_value="fixed-time")
        now.start()
        self.addCleanup(now.stop)

    def test_second_retire_keeps_existing_record_and_input(self):
        original = b'{ "previous": "record" }\n'
        self.retired.write_bytes(original)
        output = io.StringIO()
        with redirect_stdout(output):
            cl.retire_request(self.team, self.rec, "zit")
        self.assertEqual(self.retired.read_bytes(), original)
        self.assertEqual(self.rec, {"wo": "ticket", "workspace": "ws"})
        self.assertEqual(output.getvalue(), "request folder ticket already retired: kept ticket.retired.json\n")

    def test_live_vanishes_after_save_still_retired(self):
        self.live.write_bytes(b'{"wo": "ticket"}\n')
        save_record = cl.save_record

        def save_then_vanish(path, record):
            save_record(path, record)
            self.live.unlink()

        save = Mock(side_effect=save_then_vanish)
        output = io.StringIO()
        with patch.object(cl, "save_record", save), redirect_stdout(output):
            cl.retire_request(self.team, self.rec, "zit")
        save.assert_called_once()
        self.assertEqual(self.retired.read_bytes(), self.expected)
        self.assertFalse(self.live.exists())
        self.assertEqual(output.getvalue(), "removed request folder ticket (ws)\n")

    def test_permission_error_with_live_record_propagates(self):
        self.live.write_bytes(b'{"wo": "ticket"}\n')
        with patch.object(Path, "unlink", side_effect=PermissionError("denied")):
            with self.assertRaisesRegex(PermissionError, "denied"):
                cl.retire_request(self.team, self.rec, "zit")

    def test_permission_error_without_live_or_retired_record_propagates(self):
        with patch.object(Path, "unlink", side_effect=PermissionError("denied")):
            with self.assertRaisesRegex(PermissionError, "denied"):
                cl.retire_request(self.team, self.rec, "zit")

    def test_live_record_replaces_previous_retired_record(self):
        self.live.write_bytes(b'{"wo": "ticket"}\n')
        self.retired.write_bytes(b'{ "previous": "record" }\n')
        output = io.StringIO()
        with redirect_stdout(output):
            cl.retire_request(self.team, self.rec, "zit")
        self.assertEqual(self.retired.read_bytes(), self.expected)
        self.assertFalse(self.live.exists())
        self.assertEqual(output.getvalue(), "removed request folder ticket (ws)\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
