from collections.abc import Mapping

from dan.model.session_key import session_key
from dan.model.team import Session
from dan.ports.hook_team import HookTeam


def team_session_key(team: HookTeam, environ: Mapping[str, str]) -> Session | None:
    key = session_key(environ)
    return team.session(key) if key else None
