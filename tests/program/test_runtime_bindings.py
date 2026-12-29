# codechi:test zit
"""The capabilities used by each session entry."""

import os
from unittest.mock import Mock

import pytest
import subprocess
from unittest.mock import call, patch
from dan.adapters.git import GitAdapter
from dan.adapters.launchd import Launchctl
from dan.program.services import launchctl
from dan.program.session import _cron_path, open_session, prepare_session_environment, runtime_ports
from dan.runtime import check_manifests, continue_tool
from dan.runtime.check_team import setup, versions
from dan.runtime.own import Own
from dan.runtime.question import Question
from dan.runtime.supervisor import Supervisor
from dan.runtime.type_all import TypeAll
from dan.runtime.watch_agent import WatchAgent
from entry_team import ROOT

@pytest.mark.program
@pytest.mark.parametrize("system,path,expected,calls", [
    ("Darwin", "/a/bin:/b/bin", "/opt/homebrew/bin:/usr/local/bin:/usr/sbin:/usr/bin:/bin:/sbin:/a/bin:/b/bin", 1),
    ("Darwin", "/a/bin:/b/bin", "/opt/homebrew/bin:/usr/local/bin:/usr/sbin:/usr/bin:/bin:/sbin:/a/bin:/b/bin", 2),
    ("Windows", r"C:\Tools;C:\Windows\System32", r"C:\Tools;C:\Windows\System32", 2),
], ids=["darwin", "darwin-twice", "windows-twice"])
def test_cron_path(monkeypatch, system, path, expected, calls):
    monkeypatch.setattr("dan.program.session.platform.system", lambda: system)
    monkeypatch.setenv("PATH", path)
    for _ in range(calls):
        _cron_path()
        assert os.environ["PATH"] == expected


@pytest.mark.program
@pytest.mark.parametrize("system,initial,expected,calls", [
    ("Darwin", None, "/usr/bin/timeout 300 ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes", 1),
    ("Windows", None, "ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes", 2),
    ("Windows", "ssh -i k -o ConnectTimeout=5 -o BatchMode=yes", "ssh -i k -o ConnectTimeout=5 -o BatchMode=yes", 1),
    ("Windows", "ssh -i k", "ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes", 1),
], ids=["darwin-unset", "windows-unset-twice", "windows-batch-mode", "windows-no-batch-mode"])
def test_prepare_session_environment_ssh_command(monkeypatch, system, initial, expected, calls):
    monkeypatch.setenv("PATH", os.environ["PATH"])
    monkeypatch.setattr("dan.program.session.platform.system", lambda: system)
    monkeypatch.setenv("GIT_SSH_COMMAND", initial or "")
    if initial is None:
        monkeypatch.delenv("GIT_SSH_COMMAND")
    for _ in range(calls):
        prepare_session_environment(ssh=False)
        assert os.environ["GIT_SSH_COMMAND"] == expected


@pytest.mark.program
def test_runtime_ports_launchd_is_lazy(tmp_path, monkeypatch):
    created = []

    def counted_launchctl():
        created.append(launchctl())
        return created[-1]

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("dan.program.session.launchctl", counted_launchctl)
    ports = runtime_ports()
    assert len(created) == 0
    first = ports.launchd
    assert len(created) == 1
    assert first is created[0]
    assert isinstance(first, Launchctl)
    assert ports.launchd is first
    assert len(created) == 1


@pytest.mark.program
@pytest.mark.parametrize("tool,owner,names", [
    ("codeteam-check-team", setup, "say git has_file check"),
    ("codeteam-check-manifests", check_manifests, "main"),
    ("codeteam-continue", continue_tool, "TAIL ERROR MAX_PER_HOUR log teams stopped last_lines_above_box owner_refused main"),
    ("codeteam", None, "main Team cmd_wake git land_module repo_name_of"),
    ("codeteam-own", Own, "command exit_status main refused"),
    ("codeteam-question", Question, "LIMITS ask_line die one_line"),
    ("codeteam-rt", Supervisor, "cmd_register cmd_send cmd_status cmd_tick cmd_watch alive wait_gone"),
    ("codeteam-type-all", TypeAll, "answer_exit_dialog team_list"),
    ("watch-agent", WatchAgent, "PROJECTS child_state children_of default_max find_transcript seat_of waits_on"),
], ids=lambda obj: obj if isinstance(obj, str) and " " not in obj else None)
def test_session_exports(tool, owner, names, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    ports = runtime_ports(checkout=ROOT)
    if owner is None:
        assert ports.home == tmp_path
        assert isinstance(ports.launchd, Launchctl)
        assert isinstance(ports.git, GitAdapter)
        assert ports.git is ports.git
        owner = open_session(ports, None)
        assert owner.handoff_readable == ports.handoff_readable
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
        assert session.delete_github_copies("/repo", "wo/cli/x") is True
        assert run.call_args_list == [
            call(["codegraph"], capture_output=True, text=True),
            call(["git", "-C", "/repo", "push", "-q", "origin", "--delete", "wo/cli/x"], capture_output=True, text=True),
        ], run.call_args_list


@pytest.mark.program
@pytest.mark.parametrize(
    "text,expected_manifest,expected_team,string_path",
    [
        ('product = "shop"\nbase = "main"\n', {"product": "shop", "base": "main"}, "shop", False),
        ('base = "main"\n', {"base": "main"}, "dan-2x", False),
        ('product = "shop"\nbase = "main"\n', {"product": "shop", "base": "main"}, "shop", True),
    ],
    ids=["product", "filename-fallback", "string-path"],
)
def test_handoff_readable_binding(tmp_path, monkeypatch, text, expected_manifest, expected_team, string_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_TEAM", "stale-team")
    monkeypatch.setenv("HANDOFF_TEST_ENV", "retained")
    manifest_path = tmp_path / "dan-2x.toml"
    manifest_path.write_text(text)
    ports = runtime_ports()
    spy = Mock(return_value="handoff denied")
    monkeypatch.setattr("dan.program.handoff_readable.handoff_readable", spy, raising=False)

    assert ports.handoff_readable(str(manifest_path) if string_path else manifest_path, "reviewer") == "handoff denied"
    spy.assert_called_once()
    args, kwargs = spy.call_args
    assert args == (expected_manifest, "reviewer")
    assert kwargs["environ"]["CODETEAM_TEAM"] == expected_team
    assert kwargs["environ"]["HANDOFF_TEST_ENV"] == "retained"
    assert kwargs["machine_toml"] == tmp_path / ".codeteam" / "machine.toml"
    assert kwargs["manifest_path"] == manifest_path
    assert kwargs["files"] is ports.files


@pytest.mark.program
def test_manifest_readers_need_no_process(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'repo = "{tmp_path}"\nworktree_root = "{tmp_path}"\norchestrator_owns = ["private"]\n')
    ports = runtime_ports()
    team = ports.land_module().Team(manifest, create=False)
    walls = ports.wall_reader()(lane="sample", zone=".", owns=(), team_json=tmp_path / "team.json",
                                codeteam_home=tmp_path, manifest=team.manifest)
    assert walls.orchestrator_owns == ("private",)
    assert not {"proc", "_flow"}.intersection(vars(ports))


@pytest.mark.program
@pytest.mark.parametrize("socket", ["", "herdr.sock.unavailable", "local-agent"])
def test_landing_ssh_agent(tmp_path, monkeypatch, socket):
    from dan.testing.program_tools import calls, tool_environment

    tools = tool_environment(tmp_path)
    monkeypatch.setenv("PATH", tools["PATH"])
    monkeypatch.setenv("SSH_AUTH_SOCK", socket)
    monkeypatch.setenv("GIT_SSH_COMMAND", "codeteam-own /usr/bin/timeout 900 ssh")
    monkeypatch.setenv("HOME", str(tmp_path))
    with patch("dan.adapters.session.spawn_owned", return_value=17):
        ports = runtime_ports()
        owner = Own(ports)
        owner.SSH = "/usr/bin/ssh"
        assert owner.main([]) == 2
        assert calls(tmp_path, "launchctl") == []
        assert owner.main(["ssh", "peer"]) == 17
    assert calls(tmp_path, "launchctl") == ([] if socket == "local-agent" else [["getenv", "SSH_AUTH_SOCK"]])
    assert ports.env["SSH_AUTH_SOCK"] == (socket if socket == "local-agent" else str(tmp_path / "agent"))
