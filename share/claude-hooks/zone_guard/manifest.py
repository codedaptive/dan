from zone_guard.config import CT_HOME, TEAM_ROOT
from zone_guard.manifest_route import manifest_route


def manifest() -> str:
    return manifest_route(CT_HOME, TEAM_ROOT)
