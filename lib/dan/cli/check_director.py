import re
from pathlib import Path

from dan.manifest.is_director import is_director


def check_director(team, a, env, text) -> None:
    name = a.sender
    if not (_is_current_manifest(team, env) and _is_current_session(team, name, env)
            and _is_team_director(team, name)):
        raise SystemExit("Only the current team's Director can save a report")
    if (a.channel != "reports" or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,159}\.md", a.to)
            or not text.strip()):
        raise SystemExit("Use reports, a new Markdown basename ending in .md and a nonempty report")


def _is_current_manifest(team, env):
    manifest = env.get("CODETEAM_MANIFEST")
    return manifest and Path(manifest).resolve() == Path(team.manifest).resolve()


def _is_current_session(team, name, env):
    return (name == env.get("CODETEAM_SESSION") and re.fullmatch(r"[\w.-]+", name)
            and name not in (".", "..") and team.session(name))


def _is_team_director(team, name):
    return any(is_director(row) and row.get("name") == name and not row.get("external")
               for row in team.data.manifest.get("assistants", []))
