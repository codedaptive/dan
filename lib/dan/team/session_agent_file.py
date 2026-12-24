"""The agent file a session is launched with."""
from pathlib import Path

from dan.manifest.seat_harness import seat_harness
from dan.model.team import Session
from dan.team.launch_agent import launch_agent


def session_agent_file(team, s: Session) -> Path | None:
    """The seat's agent file: <launch folder>/.claude/agents/<agent>.md for a Claude seat, and
    <claude_source>/agents/<agent>.md for a Codex seat, which has no .claude folder. Missing seats,
    unavailable launch inputs, a Codex seat with no claude_source and sessions launched without an agent
    have no agent file."""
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
    if seat_harness(manifest, s.key) != "codex":
        return target.cwd / ".claude" / "agents" / f"{agent}.md"
    source = manifest.get("claude_source")
    return Path(team.expand(source)) / "agents" / f"{agent}.md" if source else None
