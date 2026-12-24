# codechi:test zit
"""Forced request-folder removal that fails keeps the record."""
import io
import json
import unittest
from contextlib import ExitStack, redirect_stderr
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders.remove import cmd_folder_remove
from dan.model.errors import JjError
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from real_requests import real_request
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


@pytest.mark.parametrize("failed", [False, True], ids=["clean-ran", "clean-failed-keeps-folder"])
def test_folder_remove_clean(tmp_path, monkeypatch, capsys, failed):
    repo, ports, team, wuji, tree, base, git = real_request(tmp_path, monkeypatch)
    zone = tmp_path / "tool/zone"
    zone.mkdir(parents=True)
    (zone / "zone.mk").write_text("CLEAN_DIRS ?= target\n")
    monkeypatch.setattr(ports, "here", tmp_path / "tool/bin")
    team.save_wo({"wo": "rwt-R", "zone": "app", "workspace": "rwt-R", "tree": str(tree), "paths": ["app"]})
    live = team.wo_file("rwt-R")
    retired = live.with_suffix(".retired.json")
    calls = []
    run = ports.proc.run

    def run_with_make(argv, **kwargs):
        if argv[0] != "make":
            return run(argv, **kwargs)
        calls.append((tuple(argv), kwargs.get("cwd")))
        return Result(2, b"", b"boom\n") if failed else Result(0)

    monkeypatch.setattr(ports.proc, "run", run_with_make)
    try:
        cmd_folder_remove(ports, team, SimpleNamespace(wo="rwt-R", force=True, drop=True, reason="test"))
        exit_code = 0
    except SystemExit as exc:
        exit_code = exc.code
    output = capsys.readouterr()
    assert calls == [(("make", "--no-print-directory", "zone-clean", f"ZONE_ROOT={tree}"), str(tree))]
    if failed:
        assert exit_code != 0
        assert "boom" in output.err
        assert tree.exists() and live.exists() and not retired.exists()
        assert json.loads(live.read_text())["clean"] == {"exit": 2}
    else:
        assert exit_code == 0
        assert not tree.exists() and not live.exists() and retired.exists()
        assert json.loads(retired.read_text())["clean"] == {"exit": 0}


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, folders_reviews, "security_findings")
    isolate(monkeypatch, folders_remove, 'entry_path')
