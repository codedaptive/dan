# codechi:test zit
"""Forced request-folder removal that fails keeps the record."""
import io
import unittest
from contextlib import ExitStack, redirect_stderr
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders.remove import cmd_folder_remove
from dan.model.errors import JjError
from dan.testing.landing_folders import folder_case
from dan.landing.folders import remove as folders_remove
from dan.landing.folders import reviews as folders_reviews
from dan.testing.landing_jobs import isolate


class FolderRemoveTests(unittest.TestCase):
    def setUp(self):
        self.ports = folder_case(entry_path=lambda *args: None, now=lambda: "fixed-time",
                                 security_findings=lambda tree: [])
        self.team = RequestTeam(self.ports)
        tree = self.team.root / "wo/app/wo-b"
        self.ports.git_history.worktrees = Mock(return_value=[
            SimpleNamespace(path=str(tree), branch="refs/heads/req/app/workspace-b")])
        self.team.save_wo({"wo": "wo-b", "zone": "app", "tree": str(tree),
                           "workspace": "workspace-b"})
        self.live = self.team.wo_file("wo-b")
        self.retired = self.live.with_suffix(".retired.json")
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.errors = self.stack.enter_context(redirect_stderr(io.StringIO()))

    def test_force_failure_reports_work_order_and_keeps_record(self):
        self.team.save_wo(dict(self.team.wo("wo-b"), joined="2026-01-01T00:00:00Z"))
        error = JjError("jj workspace remove exited 1: Error: Permission denied")
        with patch.object(self.ports.history.wuji, "remove", side_effect=error):
            with self.assertRaises(SystemExit) as caught:
                cmd_folder_remove(self.ports, self.team, SimpleNamespace(wo="wo-b", force=True, drop=False, reason=None))
        self.assertEqual(caught.exception.code, 1)
        self.assertIn("wo-b", self.errors.getvalue())
        self.assertIn("Permission denied", self.errors.getvalue())
        self.assertTrue(self.ports.files.exists(self.live))
        self.assertFalse(self.ports.files.exists(self.retired))


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, folders_reviews, "security_findings")
    isolate(monkeypatch, folders_remove, 'entry_path')
