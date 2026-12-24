from dan.model.session_key import session_key
from dan.ports.cli import CommandPorts
from dan.ports.team_session_key import team_session_key
from dan.team.team import Team


def memory_caller(ports: CommandPorts, team: Team, verb: str) -> str | None:
    key = session_key(ports.env)
    if not key:
        return None
    session = team_session_key(team, ports.env)
    if session is None:
        raise SystemExit(f"codeteam2 {verb}: CODETEAM_SESSION={key} names no session of team "
                         f"{team.manifest}; nothing was written.")
    return session.key
