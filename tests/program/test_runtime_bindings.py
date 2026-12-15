"""The capabilities used by each session entry."""

import os
from unittest.mock import Mock

import pytest
import subprocess
from unittest.mock import call, patch
from dan.program.session import open_session, runtime_ports
from dan.runtime import check_manifests, continue_tool
from dan.runtime.check_team import setup, versions
from dan.runtime.own import Own
from dan.runtime.question import Question
from dan.runtime.supervisor import Supervisor
from dan.runtime.type_all import TypeAll
from dan.runtime.watch_agent import WatchAgent
from entry_team import ROOT

@pytest.mark.program
@pytest.mark.parametrize("tool,owner,names", [
    ("codeteam-check-team", setup, "say git has_file runner_checks check"),
    ("codeteam-check-manifests", check_manifests, "main"),
    ("codeteam-continue", continue_tool, "TAIL ERROR MAX_PER_HOUR log teams stopped last_lines_above_box owner_refused main"),
    ("codeteam", None, "main Team cmd_wake git land_module repo_name_of"),
    ("codeteam-own", Own, "command exit_status main refused"),
    ("codeteam-question", Question, "LIMITS ask_line die one_line"),
    ("codeteam-rt", Supervisor, "cmd_register cmd_send cmd_status cmd_sweep cmd_tick cmd_watch alive wait_gone"),
    ("codeteam-type-all", TypeAll, "answer_exit_dialog team_list"),
    ("watch-agent", WatchAgent, "PROJECTS child_state children_of default_max find_transcript seat_of waits_on"),
], ids=lambda obj: obj if isinstance(obj, str) and " " not in obj else None)
def test_session_exports(tool, owner, names, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    ports = runtime_ports(checkout=ROOT)
    if owner is None:
        owner = open_session(ports, None)
        second = open_session(runtime_ports(checkout=ROOT), None)
        assert owner.Team.session is owner
        assert owner._rt().ports is ports
        assert owner.cmd_wake.__self__ is owner
        assert owner.git.args[0] is ports
        assert owner._REMOTE_HEADS is not second._REMOTE_HEADS
    elif isinstance(owner, type):
        owner = owner(ports)
    elif tool == "codeteam-check-team":
        assert callable(versions.tool_versions)
    assert all(hasattr(owner, name) for name in names.split())


@pytest.mark.program
@pytest.mark.parametrize(("stat", "expected"), [(5, False), (2, True)], ids=["zombie", "live"])
def test_alive_permission_denied(monkeypatch, stat, expected):
    from dan.adapters import proc

    monkeypatch.setattr(proc, "_read_proc", lambda pid: (stat, 0, 0))
    monkeypatch.setattr(os, "kill", Mock(side_effect=PermissionError))
    assert proc.ProcAdapter().pid_alive(4242) is expected


@pytest.mark.program
def test_session_process_options(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    session = open_session(runtime_ports(run=lambda *a, **kw: subprocess.run(*a, **kw)), None)
    with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "out", "err")) as run:
        assert session.codegraph_run(["codegraph"]) == (0, "out", "err")
        assert session.delete_github_copies("/repo", "wo/cli/x", True, True) == (True, True)
        assert run.call_args_list == [
            call(["codegraph"], capture_output=True, text=True),
            call(["git", "-C", "/repo", "push", "-q", "origin", "--delete", "wo/cli/x"], capture_output=True, text=True),
            call(["git", "-C", "/repo", "push", "-q", "origin", "--delete", "refs/backup/wo/cli/x"],
                 capture_output=True, text=True),
        ], run.call_args_list
