# codechi:test zit
import json
import signal
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.model.process import Result
from dan.runtime.supervisor import Supervisor


@pytest.mark.parametrize(
    "case,stopped",
    [
        pytest.param("match", True, id="recorded-match"),
        pytest.param("birth", False, id="birth-differs"),
        pytest.param("command", False, id="command-differs"),
        pytest.param("cwd", False, id="cwd-differs"),
        pytest.param("cwd-unreadable", False, id="cwd-unreadable"),
        pytest.param("unrecorded", False, id="no-registry-record"),
        pytest.param("dead-pid", False, id="dead-pid"),
        pytest.param("asleep", False, id="asleep"),
    ],
)
def test_cmd_teardown_stops_live_sessions(case, stopped, runtime_session, shared_files, capsys):
    home = Path("/state")
    worktree = Path("/worktrees/lane")
    shared_files.ensure_folder(home)
    shared_files.ensure_folder(worktree)
    shared_files.write_text(home / "team.json", json.dumps({
        "lanes": {"lane": {"path": ".", "workdir": str(worktree)}},
        "created_worktrees": [{"path": str(worktree), "repo": "/repo"}],
    }))
    shared_files.write_text(home / "sessions.json", '{"lane": {"id": "session-one"}}')
    team = SimpleNamespace(team_file=home / "team.json", sessions_file=home / "sessions.json",
                           product="team", root=Path("/root"), home=home,
                           manifest=Path("/manifests/team.toml"), repo=Path("/repo"),
                           restart_file=lambda: Path("/root/restart"), staff=lambda: [], tiers=lambda: [], pins=[],
                           tier_dir=lambda tier: Path("/root") / tier, m={}, assistants={},
                           lane_class_of=lambda name: ("", "", ""), lane_permission_mode="")
    ports = runtime_session.ports
    ports.which = lambda name: "codegraph" if name == "codegraph" else None
    ports.remove_tree = lambda path, **kwargs: shared_files.remove_tree(path)
    ports.process_tools = lambda: Supervisor(ports)
    proc = ports.proc
    proc.programs["claude"] = lambda call: (60, Result(0))
    proc.programs["worker"] = lambda call: (60, Result(0))
    proc.programs["git"] = lambda call: (0, Result(0))
    proc.programs["codegraph"] = lambda call: (0, Result(
        0, json.dumps([{"root": str(worktree)}]).encode() if call.argv[2] == "list" else b""))
    argv = ["worker" if case == "command" else "claude"]
    if case != "match":
        argv += ["--session-id", "session-one"]
    target = proc.spawn_detached(argv, cwd=str(worktree))
    other = proc.spawn_detached(["claude", "--session-id", "session-two"], cwd="/elsewhere")
    if case == "cwd-unreadable":
        cwd = proc.cwd
        proc.cwd = lambda pid: None if pid == target else cwd(pid)
    registry = {} if case == "unrecorded" else {"lane": {
        "state": "asleep" if case == "asleep" else "awake",
        "pid": 999999 if case == "dead-pid" else None if case == "asleep" else target,
        "birth": "1.000000" if case in ("birth", "cwd-unreadable") else proc.birth(target),
        "cwd": "/elsewhere" if case in ("cwd", "cwd-unreadable") else str(worktree), "sid": "session-one",
    }}
    shared_files.write_text(home / "registry.json", json.dumps(registry))

    runtime_session.cmd_teardown(team, SimpleNamespace(dry_run=False))

    output = capsys.readouterr().out
    assert proc.processes[other].exit_signal is None
    assert proc.pid_alive(other)
    if stopped:
        assert proc.processes[target].exit_signal == signal.SIGTERM
        assert not proc.pid_alive(target)
        assert "  lane: stopped" in output
        assert "worktree lane: removed" in output
        assert "worktree lane: kept" not in output
        assert not shared_files.exists(home)
    else:
        assert proc.processes[target].exit_signal is None
        assert proc.pid_alive(target)
        if case == "unrecorded":
            assert "lane: running but not in the registry; stop it by hand (no pattern kill)" in output
        elif case in ("dead-pid", "asleep"):
            status = "pid 999999 is dead" if case == "dead-pid" else "shows it asleep"
            assert f"lane: registry {status}, but session session-one is running; stop it by hand (no pattern kill)" in output
            assert "running but not in the registry" not in output
        else:
            assert "lane: kill refused (" in output
            assert "left, worktree kept" in output
        assert shared_files.exists(worktree)
        assert "worktree lane: kept" in output
        assert shared_files.exists(home)
        assert any("kept" in line and str(home) in line for line in output.splitlines())
        commands = [process.invocation.argv for process in proc.processes.values()]
        assert ("codegraph", "project", "list", "--json") in commands
        assert ("codegraph", "project", "remove", str(worktree)) not in commands
