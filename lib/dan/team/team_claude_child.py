"""Start a Codex seat's Claude child as its own `claude -p` process (herdr-core 17.9)."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.manifest.seats import seat_name
from dan.model.check_launch import check_launch
from dan.model.errors import ProcessError

from .team_claude_child_launch import ClaudeChildLaunch

if TYPE_CHECKING:
    from .team import Team


def launch_claude_child(
    team: Team, parent_seat: str, model: str, prompt: str, cwd: Path, deadline: float | None = None
) -> ClaudeChildLaunch:
    """Spawn the child detached and return without waiting. A refused or unavailable launch is answered, not raised."""
    flags = ["-p", "--model", model, "--", prompt]
    env = dict(team.ports.env)
    try:
        seat = _check(team, parent_seat, flags, env)
    except ValueError as error:
        return ClaudeChildLaunch(False, None, None, str(error))
    claude = team.ports.seats.launch_target(team.team_json(), seat.key).claude_bin
    probe = team.probe_factory(team.proc, "claude", path=claude)
    if found := probe.probe() if deadline is None else probe.probe(timeout=deadline):
        return _report_unavailable(team, f"{found.driver} unavailable: {found.reason}")
    child_id = team.ports.clock.new_sid()
    folder = team.dir / "claude-children"
    try:
        team.ports.files.ensure_folder(folder)
        report = team.ports.files.resolve(folder) / f"{child_id}.report"
        team.proc.spawn_detached([claude, *flags], cwd=str(cwd), env=env, log=str(report))
    except (OSError, ProcessError) as error:
        return _report_unavailable(team, f"claude child did not start: {error}")
    return ClaudeChildLaunch(True, child_id, report, None)


def _check(team, parent_seat, flags, env):
    seat = team.session(parent_seat)
    if seat is None or seat.harness != "codex":
        raise ValueError(f"{parent_seat} is not a Codex seat of this team")
    routing = team.data.manifest.get("routing")
    check_launch(seat.display, flags, env, {}, routing=routing, parent=seat.harness)
    return seat


def _report_unavailable(team, reason):
    """Log the reason and post it to the orchestrator as a NOTE."""
    team.ports.log(f"codeteam: {reason}")
    orc = seat_name(team.data.manifest, "orchestrator")
    try:
        team.post(team.data.general, "codeteam", "NOTE", orc, " ".join(reason.split()))
    except OSError as error:
        team.ports.log(f"codeteam: the NOTE to {orc} was not filed: {error}")
    return ClaudeChildLaunch(False, None, None, reason)
