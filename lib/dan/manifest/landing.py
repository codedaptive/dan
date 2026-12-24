"""The landing settings shared by patrol and the session library."""

from pathlib import PurePath

from dan.manifest.branch_lines import branch_lines
from dan.model.errors import ManifestError


def jin2(manifest) -> bool:
    land = manifest.get("land") or {}
    jin = land.get("jin")
    return type(jin) is int and jin == 2


def landing(t):
    """The team lands with codeteam-land (branch flow v5.4 or v5.5; `land_v55` tells them apart)."""
    return bool((t.m.get("land") or {}).get("enabled"))


def landing_branch(t, line: str | None = None) -> str:
    name = (t.m.get("land") or {}).get("landing", "landing")
    if line is None:
        return name
    developments = [branch.develop for branch in branch_lines(t.m)]
    if line not in developments:
        raise ManifestError(f"unknown line {line}; choose from {', '.join(developments)}")
    if t.m.get("mode") == "lab":
        return line
    if line == developments[0]:
        return name
    return f"{name}-{line.removeprefix('develop-')}"


def land_v55(t) -> bool:
    return uses_v55(t.m)


def uses_v55(manifest):
    land = manifest.get("land")
    if not isinstance(land, dict):
        return False
    return land.get("v55", land.get("enabled") is True) is True


def jin_explicitly_off(team) -> bool:
    if not isinstance(team, dict):
        return False
    land = team.get("land")
    if not isinstance(land, dict):
        return False
    jin = land.get("jin")
    return type(jin) is int and jin == 0


def jin_off_team_tree(team, folder: str, team_root: str | None) -> bool:
    if not (isinstance(folder, str) and isinstance(team_root, str) and team_root):
        return False
    if not PurePath(team_root).is_absolute():
        raise ManifestError(f"team root {team_root} is not absolute")
    return jin_explicitly_off(team) and PurePath(folder).is_relative_to(PurePath(team_root))
