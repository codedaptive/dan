# codechi:test zit
import json
import signal
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.model.process import Result
from dan.runtime.supervisor import Supervisor


@pytest.mark.parametrize(
    "case,line,exit_code",
    [
        pytest.param("no-record", "lane: running but not in the registry; stop it by hand (no pattern kill)", 1, id="no-record"),
        pytest.param("dead-pid", "lane: registry pid 999999 is dead, but session session-one is running; stop it by hand (no pattern kill)", 1, id="dead-pid"),
        pytest.param("asleep", "lane: registry shows it asleep, but session session-one is running; stop it by hand (no pattern kill)", 1, id="asleep"),
        pytest.param("refused", "lane: kill refused (", 1, id="refused"),
        pytest.param("still-running", "lane: STILL RUNNING (see registry)", 1, id="still-running"),
        pytest.param("stopped", "lane: dark", 0, id="stopped"),
        pytest.param("already-dark", "lane: already dark", 0, id="already-dark"),
    ],
)
def test_cmd_sleep_stops_sessions(case, line, exit_code, runtime_session, shared_files, capsys):
    home = Path("/state")
    worktree = Path("/worktrees/lane")
    shared_files.ensure_folder(home)
    shared_files.ensure_folder(worktree)
    shared_files.write_text(home / "team.json", json.dumps({"lanes": {"lane": {}}}))
    shared_files.write_text(home / "sessions.json", '{"lane": {"id": "session-one"}}')
    team = SimpleNamespace(home=home, team_file=home / "team.json", sessions_file=home / "sessions.json",
                           assistants={}, managed=lambda name: True, sleep_clean="", m={},
                           inbox=lambda name: home / "inbox" / name)
    ports = runtime_session.ports
    ports.env.pop("CODETEAM_SESSION", None)
    ports.process_tools = lambda: Supervisor(ports)
    proc = ports.proc
    proc.programs["claude"] = lambda call: (60, Result(0))
    target = None if case == "already-dark" else proc.spawn_detached(
        ["claude", "--session-id", "session-one"], cwd=str(worktree))
    registry = {} if case in ("no-record", "already-dark") else {"lane": {
        "state": "asleep" if case == "asleep" else "awake",
        "pid": 999999 if case == "dead-pid" else None if case == "asleep" else target,
        "birth": "1.000000" if case == "refused" else proc.birth(target),
        "cwd": str(worktree), "sid": "session-one",
    }}
    shared_files.write_text(home / "registry.json", json.dumps(registry))
    if case == "still-running":
        proc.denied.add(target)

    with pytest.raises(SystemExit) if exit_code else nullcontext() as raised:
        runtime_session.cmd_sleep(team, SimpleNamespace(name="lane", force=False))
    if exit_code:
        assert raised.value.code == exit_code
    output = capsys.readouterr().out
    assert line in output
    if case in ("dead-pid", "asleep"):
        assert "running but not in the registry" not in output
    if case in ("no-record", "dead-pid", "asleep", "refused", "still-running"):
        assert proc.pid_alive(target)
        assert proc.processes[target].exit_signal is None
    if case == "refused":
        assert json.loads(shared_files.read_text(home / "registry.json"))["lane"]["pid"] == target
    if case == "stopped":
        assert proc.processes[target].exit_signal == signal.SIGTERM
        assert not proc.pid_alive(target)
        record = json.loads(shared_files.read_text(home / "registry.json"))["lane"]
        assert (record["state"], record["pid"], record["slept_by"]) == ("asleep", None, "sleep")
