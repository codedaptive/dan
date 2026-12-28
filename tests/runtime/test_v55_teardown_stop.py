# codechi:test zit
import signal
from pathlib import Path
from types import SimpleNamespace

from dan.model.process import Result


def test_cmd_teardown_stops_live_sessions(runtime_session, shared_files, capsys):
    shared_files.ensure_folder(Path("/state"))
    shared_files.write_text(Path("/state/team.json"), '{"created_worktrees": []}')
    shared_files.write_text(Path("/state/sessions.json"), '{"lane": {"id": "session-one"}}')
    team = SimpleNamespace(team_file=Path("/state/team.json"), sessions_file=Path("/state/sessions.json"),
                           product="team", root=Path("/root"), home=Path("/home"),
                           manifest=Path("/manifests/team.toml"), repo=Path("/repo"),
                           restart_file=lambda: Path("/root/restart"), staff=lambda: [], tiers=lambda: [], pins=[],
                           tier_dir=lambda tier: Path("/root") / tier)
    runtime_session.ports.which = lambda name: None
    proc = runtime_session.ports.proc
    proc.programs["claude"] = lambda call: (60, Result(0))
    target = proc.spawn_detached(["claude", "--session-id", "session-one"], cwd="/home/team")
    other = proc.spawn_detached(["claude", "--session-id", "session-two"], cwd="/home/team")

    runtime_session.cmd_teardown(team, SimpleNamespace(dry_run=False))

    assert proc.processes[target].exit_signal == signal.SIGTERM
    assert not proc.pid_alive(target)
    assert proc.processes[other].exit_signal is None
    assert proc.pid_alive(other)
    assert "  lane: stopped" in capsys.readouterr().out
