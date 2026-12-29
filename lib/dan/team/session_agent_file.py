"""The agent file a session is launched with."""
from pathlib import Path

from dan.manifest.seat_harness import seat_harness
from dan.manifest.seats import loop_seat_name
from dan.model.errors import ManifestError
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.team.launch_agent import launch_agent
from dan.team.record_seat_fault import record_seat_fault


def session_agent_file(team, s: Session) -> Path | None:
    """The seat's agent file: <launch folder>/.claude/agents/<agent>.md for a Claude seat, and
    <claude_source>/agents/<agent>.md for a Codex seat, which has no .claude folder. Missing seats,
    unavailable launch inputs, a Codex seat with no claude_source and sessions launched without an agent
    have no agent file. A seat whose harness the manifest refuses has none either, and records a seat fault."""
    ports, team_json = getattr(team, "ports", None), getattr(team, "team_json", None)
    if ports is None or team_json is None:
        return None
    try:
        target = ports.seats.launch_target(team_json(), s.key)
    except KeyError:
        return None
    agent = launch_agent(team.cfg, s.kind, s.key, target.agent)
    if not agent:
        return None
    manifest = ports.seats.data.manifest
    try:
        harness = seat_harness(manifest, s.key)
    except ManifestError as exc:
        _refuse(ports, s, str(exc))
        return None
    if harness != "codex":
        return target.cwd / ".claude" / "agents" / f"{agent}.md"
    source = manifest.get("claude_source")
    return Path(team.expand(source)) / "agents" / f"{agent}.md" if source else None


def _refuse(ports, s: Session, reason: str) -> None:
    record_seat_fault(
        ports.files, ports.clock, fault_log_path(ports.files.expanduser("~")), reason=reason, folder=str(s.cwd),
        log=ports.log, who=s.display, orchestrator=loop_seat_name(ports.seats.data.manifest, "orchestrator"),
        send=lambda recipient, body: ports.log(f"{recipient}: {body}"))
    ports.log(f"{s.display}: seat fault; agent file refused ({reason})")
