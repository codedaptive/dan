from dan.ports.cli import CommandPorts
from dan.team.team import Team


def memory_caller(ports: CommandPorts, team: Team, verb: str) -> str | None:
    key = ports.env.get("CODETEAM_SESSION")
    if not key:
        return None
    session = team.session(key)
    if session is None:
        raise SystemExit(f"codeteam2 {verb}: CODETEAM_SESSION={key} names no session of team "
                         f"{team.manifest}; nothing was written.")
    return session.key
