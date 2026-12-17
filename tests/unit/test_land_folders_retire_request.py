# codechi:test zit
"""Retiring request records handles repeats and unlink races."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders.retirement import retire_request
from dan.testing.landing_folders import folder_case
from dan.landing.folders import retirement as folders_retirement
from dan.testing.landing_jobs import isolate


class RetireRequestTests(unittest.TestCase):
    def setUp(self):
        self.ports = folder_case(now=lambda: "fixed-time")
        self.team = RequestTeam(self.ports)
        self.files = self.ports.files
        self.live = self.team.wo_file("ticket")
        self.retired = self.live.with_suffix(".retired.json")
        self.rec = {"wo": "ticket", "workspace": "ws"}
        self.expected = (b'{\n "wo": "ticket",\n "workspace": "ws",\n'
                         b' "retired": "fixed-time",\n "removed_by": "zit"\n}\n')

    def test_second_retire_keeps_existing_record_and_input(self):
        original = b'{ "previous": "record" }\n'
        self.files.write(self.retired, original)
        output = io.StringIO()
        with redirect_stdout(output):
            retire_request(self.ports, self.team, self.rec, "zit")
        self.assertEqual(self.files.read_bytes(self.retired), original)
        self.assertEqual(self.rec, {"wo": "ticket", "workspace": "ws"})
        self.assertEqual(output.getvalue(), "request folder ticket already retired: kept ticket.retired.json\n")

    def test_live_vanishes_after_save_still_retired(self):
        self.files.write(self.live, b'{"wo": "ticket"}\n')
        save_record = self.ports.save_record

        def save_then_vanish(path, record):
            save_record(path, record)
            self.files.remove(self.live)

        save = Mock(side_effect=save_then_vanish)
        output = io.StringIO()
        with patch.object(self.ports, "save_record", save), redirect_stdout(output):
            retire_request(self.ports, self.team, self.rec, "zit")
        save.assert_called_once()
        self.assertEqual(self.files.read_bytes(self.retired), self.expected)
        self.assertFalse(self.files.exists(self.live))
        self.assertEqual(output.getvalue(), "removed request folder ticket (ws)\n")

    def test_permission_error_with_live_record_propagates(self):
        self.files.write(self.live, b'{"wo": "ticket"}\n')
        with patch.object(self.files, "remove", side_effect=PermissionError("denied")):
            with self.assertRaisesRegex(PermissionError, "denied"):
                retire_request(self.ports, self.team, self.rec, "zit")

    def test_permission_error_without_live_or_retired_record_propagates(self):
        with patch.object(self.files, "remove", side_effect=PermissionError("denied")):
            with self.assertRaisesRegex(PermissionError, "denied"):
                retire_request(self.ports, self.team, self.rec, "zit")

    def test_live_record_replaces_previous_retired_record(self):
        self.files.write(self.live, b'{"wo": "ticket"}\n')
        self.files.write(self.retired, b'{ "previous": "record" }\n')
        output = io.StringIO()
        with redirect_stdout(output):
            retire_request(self.ports, self.team, self.rec, "zit")
        self.assertEqual(self.files.read_bytes(self.retired), self.expected)
        self.assertFalse(self.files.exists(self.live))
        self.assertEqual(output.getvalue(), "removed request folder ticket (ws)\n")


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, folders_retirement, 'now', 'save_record')
