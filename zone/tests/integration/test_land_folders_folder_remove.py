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
from dan.testing.landing_folders import folder_case, literal_git_program
from dan.testing.wujiflow import history_store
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
        history = self.ports.git_history
        history.init(str(self.team.repo))
        history_store(history, self.team.repo, {"app/a": "base"}, remote=False)
        self.team.save_wo(dict(self.team.wo("wo-b"), joined="2026-01-01T00:00:00Z",
                               joined_tip=history.resolve(self.team.repo, "refs/heads/main")))
        error = JjError("jj workspace remove exited 1: Error: Permission denied")
        with patch.object(self.ports.history.wuji, "remove", side_effect=error):
            with self.assertRaises(SystemExit) as caught:
                cmd_folder_remove(self.ports, self.team, SimpleNamespace(wo="wo-b", force=True, drop=False, reason=None))
        self.assertEqual(caught.exception.code, 1)
        self.assertIn("wo-b", self.errors.getvalue())
        self.assertIn("Permission denied", self.errors.getvalue())
        self.assertTrue(self.ports.files.exists(self.live))
        self.assertFalse(self.ports.files.exists(self.retired))


@pytest.mark.parametrize("scenario,clean_exit,clean_line", [
    ("clean-failed", 7, "wo-b: removed; make clean exited 7"),
    ("clean-failed-exit-2", 2, "wo-b: removed; make clean exited 2"),
    ("force-unsaved", 0, ""),
    ("detached-refused", 0, ""),
    ("not-contained-refused", 0, ""),
], ids=["clean-failed", "clean-failed-exit-2", "force-unsaved", "detached-refused", "not-contained-refused"])
def test_folder_remove_clean_result(capsys, scenario, clean_exit, clean_line):
    ports = folder_case(entry_path=lambda *args: None, now=lambda: "fixed-time",
                        security_findings=lambda tree: [])
    team = RequestTeam(ports)
    tree = team.root / "wo/app/wo-b"
    history = ports.git_history
    history.init(str(team.repo))
    wuji = history_store(history, team.repo, {"app/a": "base"}, remote=False)
    history.create_branch(str(team.repo), "zone/app", "main")
    wuji.initialize(team.repo, "main", "integration", {"app": ["app"]})
    wuji.request_folder(team.repo, "app", "workspace-b", tree, ("app",))
    ports.history.wuji = wuji
    team.save_wo({"wo": "wo-b", "zone": "app", "tree": str(tree),
                  "workspace": "workspace-b", "paths": ["app"]})
    if scenario == "force-unsaved":
        history.working(tree).files["app/a"] = b"unsaved edit"
    if scenario in ("detached-refused", "not-contained-refused"):
        history.working(tree).files["app/a"] = b"unjoined commit"
        history.stage(tree)
        history.commit(tree, "unjoined")
        if scenario == "detached-refused":
            history.checkout(tree, "HEAD", detached=True)

    literal_git = literal_git_program(history)

    def git(call):
        if "GIT_LITERAL_PATHSPECS" in call.env:
            return literal_git(call)
        if "--show-toplevel" in call.argv:
            return 0, Result(0, f"{tree}\n".encode())
        if "--absolute-git-dir" in call.argv:
            return 0, Result(0)
        status = history.status(tree)
        text = "".join(f"{value} {path}\0" for path, value in status.items())
        return 0, Result(0, text.encode())

    ports.proc.programs["git"] = git
    events = []
    default_make = ports.proc.programs["make"]

    def make(call):
        events.append("make clean")
        if clean_exit:
            return 0, Result(clean_exit, b"", b"boom\nkept cargo-target\n")
        return default_make(call)

    def emit(message, **kwargs):
        if "unsaved work saved to" in message:
            events.append("unsaved work saved")
        print(message, **kwargs)

    ports.proc.programs["make"] = make
    ports.emit = emit
    try:
        cmd_folder_remove(ports, team, SimpleNamespace(wo="wo-b", force=scenario == "force-unsaved",
                                                       drop=False, reason=None))
        exit_code = 0
    except SystemExit as error:
        exit_code = error.code
    output = capsys.readouterr()
    live = team.wo_file("wo-b")
    retired = live.with_suffix(".retired.json")
    if clean_exit:
        assert exit_code == 8
        lines = output.out.splitlines()
        assert clean_line in lines
        assert lines[lines.index(clean_line) + 1] == "boom; kept cargo-target"
        assert f"make clean exited {clean_exit} in {tree}" in output.err
        assert not ports.files.exists(tree) and not ports.files.exists(live)
        assert json.loads(ports.files.read_text(retired))["clean"] == {"exit": clean_exit}
    elif scenario == "force-unsaved":
        assert events == ["unsaved work saved", "make clean"]
        assert exit_code == 0
        assert "wo-b: unsaved work saved to" in output.out
        assert not ports.files.exists(tree) and ports.files.exists(retired)
    else:
        assert exit_code == 1
        if scenario == "not-contained-refused":
            assert "not contained" in output.err
        else:
            assert "no branch" in output.err
        assert events == []
        assert ports.files.exists(tree) and ports.files.exists(live) and not ports.files.exists(retired)


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, folders_reviews, "security_findings")
    isolate(monkeypatch, folders_remove, 'entry_path')
