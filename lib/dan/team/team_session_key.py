from collections.abc import Mapping

from dan.model.team import Session
from dan.team.team import Team


def team_session_key(team: Team, environ: Mapping[str, str]) -> Session | None:
    key = environ.get("CODETEAM_SESSION")
    return team.session(key) if key else None
