import os

from zone_guard.config import CT_HOME, TEAM_ROOT


def manifest():
    m = os.environ.get("CODETEAM_MANIFEST")
    if m:
        return os.path.expanduser(m)
    name = TEAM_ROOT.name if TEAM_ROOT else ""
    return str(CT_HOME / "teams" / f"{name.removeprefix('team-')}.toml")
