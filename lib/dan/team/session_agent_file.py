"""The agent file a session is launched with."""
from pathlib import Path

from dan.model.team import Session
from dan.team.launch_agent import launch_agent


def session_agent_file(team, s: Session) -> Path | None:
    """<launch folder>/.claude/agents/<agent>.md from the seat source and launch_agent. Missing seats,
    unavailable launch inputs and sessions launched without an agent have no agent file."""
    ports, team_json = getattr(team, "ports", None), getattr(team, "team_json", None)
    if ports is None or team_json is None:
        return None
    try:
        target = ports.seats.launch_target(team_json(), s.key)
    except KeyError:
        return None
    agent = launch_agent(team.cfg, s.kind, s.key, target.agent)
    return target.cwd / ".claude" / "agents" / f"{agent}.md" if agent else None
