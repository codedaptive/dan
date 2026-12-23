from collections.abc import Mapping

from dan.model.team import Session
from dan.ports.hook_team import HookTeam


def team_session_key(team: HookTeam, environ: Mapping[str, str]) -> Session | None:
    key = environ.get("CODETEAM_SESSION")
    return team.session(key) if key else None
