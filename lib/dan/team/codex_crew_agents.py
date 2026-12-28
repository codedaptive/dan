from __future__ import annotations

import tomllib
from typing import TYPE_CHECKING

from dan.model.errors import TextError
from dan.team.seat_codex_home import seat_codex_home
from dan.team.team_session_env import apply_overrides, session_overrides

if TYPE_CHECKING:
    from dan.model.team import Session
    from dan.ports.files import Files
    from dan.ports.team import AgentCheck

_KEYS = ("name", "description", "developer_instructions")


def _agent_name(files: Files, path) -> str | None:
    try:
        table = tomllib.loads(files.read_text(path))
    except (OSError, TextError, tomllib.TOMLDecodeError):
        return None
    return table["name"] if all(isinstance(table.get(k), str) for k in _KEYS) else None


def codex_crew_agents(files: Files, rt: AgentCheck, s: Session, rec: dict) -> set[str] | None:
    """Return names from complete agent TOMLs, or None if CODEX_HOME is refused."""
    team = rt.team
    environ = {k: team.expand(v) for k, v in (team.data.manifest.get("env") or {}).items()}
    apply_overrides(environ, session_overrides(team.cfg, s.key, s), team.expand)
    home = seat_codex_home(files, team.ports.clock, rt, files.expanduser("~"), s, rec, environ, team.expand)
    if home is None:
        return None
    names = (_agent_name(files, p) for p in files.glob(home / "agents", "*.toml"))
    return {n for n in names if n is not None}
