"""The agent file a session is launched with."""
from pathlib import Path

from dan.team.launch_agent import launch_agent
from dan.model.team import Session
from codeteam2.program import v1


def session_agent_file(team, s: Session) -> Path | None:
    """<launch folder>/.claude/agents/<agent>.md from v1's launch target and launch_agent; None when the team has
    no v1 parts, v1 does not know the session, or it launches without an agent."""
    t, team_json = getattr(team, "t", None), getattr(team, "team_json", None)
    if t is None or team_json is None:
        return None
    try:
        cwd, _, agent, *_ = v1.launch_target(t, team_json(), s.key)
    except KeyError:
        return None
    agent = launch_agent(team.cfg, s.kind, s.key, agent)
    return Path(cwd) / ".claude" / "agents" / f"{agent}.md" if agent else None
